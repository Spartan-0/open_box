import base64
from datetime import datetime, timedelta, timezone
import io
import json
import unittest
from urllib.error import HTTPError
from wsgiref.util import setup_testing_defaults

from private_market_api.app import AlpacaData, MarketError, MarketService, build_app, parse_trade, normalize_symbol

NOW = datetime(2026, 12, 18, 16, tzinfo=timezone.utc)
PASSWORD = "test-only-long-password-abc"
ENV = {"MARKET_APP_USERNAME": "research", "MARKET_APP_PASSWORD": PASSWORD}

def payload(symbol="AAPL", when=NOW, price=198.25):
    return {"symbol": symbol, "currency": "USD", "trade": {"p": price, "t": when.isoformat(), "x": "V"}}

class FakeProvider:
    def __init__(self, when=NOW):
        self.calls = []
        self.when = when
    def latest_trade(self, symbol):
        self.calls.append(symbol)
        return payload(symbol, self.when)

def invoke(app, path="/api/quote", query="symbol=AAPL", auth=True, method="GET"):
    env = {"REQUEST_METHOD": method, "PATH_INFO": path, "QUERY_STRING": query}
    setup_testing_defaults(env)
    if auth is True:
        env["HTTP_AUTHORIZATION"] = "Basic " + base64.b64encode(("research:" + PASSWORD).encode()).decode()
    elif isinstance(auth, str):
        env["HTTP_AUTHORIZATION"] = auth
    received = {}
    def start(status, headers):
        received.update(status=int(status.split()[0]), headers=dict(headers))
    body = b"".join(app(env, start))
    received["body"] = json.loads(body) if received["headers"]["Content-Type"].startswith("application/json") else body
    return received

class MarketTests(unittest.TestCase):
    def setUp(self):
        self.provider = FakeProvider()
        self.tick = 0
        self.wall = NOW
        self.service = MarketService(self.provider, lambda: self.tick, lambda: self.wall)
        self.app = build_app(ENV, self.service)

    def test_private_data_and_mobile_dashboard_require_auth(self):
        for path in ("/", "/app.js", "/style.css", "/api/quote"):
            self.assertEqual(invoke(self.app, path=path, auth=False)["status"], 401)
        self.assertEqual(invoke(self.app, auth="Basic bad")["status"], 401)
        self.assertEqual(self.provider.calls, [])
        self.assertEqual(invoke(self.app, path="/", auth=True)["status"], 200)

    def test_missing_or_weak_password_fail_closed(self):
        for env in ({}, {**ENV, "MARKET_APP_PASSWORD": "weak"}):
            app = build_app(env, self.service)
            self.assertEqual(invoke(app)["status"], 503)
            self.assertEqual(invoke(app, path="/healthz", auth=False)["status"], 503)

    def test_health_is_minimal(self):
        self.assertEqual(invoke(self.app, path="/healthz", auth=False)["body"], {"status": "up"})

    def test_arbitrary_symbols_and_attributes(self):
        r = invoke(self.app, query="symbol=brk.b")
        self.assertEqual(r["status"], 200)
        self.assertEqual(r["body"]["symbol"], "BRK.B")
        self.assertEqual(r["body"]["provider"], "Alpaca")
        self.assertEqual(r["body"]["feed"], "IEX")
        self.assertEqual(r["body"]["freshness"], "recent_trade")
        self.assertEqual(r["body"]["trade_timestamp"], NOW.isoformat())
        self.assertEqual(r["headers"]["Cache-Control"], "no-store")
        self.assertNotIn("Access-Control-Allow-Origin", r["headers"])

    def test_invalid_symbols_and_queries(self):
        for query in ("symbol=https%3A%2F%2Fbad", "symbol=", "symbol=AAPL&symbol=MSFT", "symbol=AAPL&other=x", "", "x=1&y=2&z=3&w=4"):
            self.assertEqual(invoke(self.app, query=query)["status"], 400)
        self.assertEqual(self.provider.calls, [])

    def test_cached_observation_recomputes_age(self):
        self.service.latest("AAPL")
        self.tick = 10
        self.wall += timedelta(seconds=125)
        q = self.service.latest("AAPL")
        self.assertEqual(q["delivery"], "cache")
        self.assertEqual(q["freshness"], "stale_trade")
        self.assertEqual(q["age_seconds"], 125)
        self.assertEqual(self.provider.calls, ["AAPL"])
        self.tick = 16
        self.assertEqual(self.service.latest("AAPL")["delivery"], "provider")

    def test_old_trade_is_not_live(self):
        self.provider.when -= timedelta(hours=12)
        q = invoke(self.app)["body"]
        self.assertEqual(q["freshness"], "stale_trade")
        self.assertEqual(q["age_seconds"], 43200)

    def test_bad_provider_response_not_quote(self):
        for raw in ({}, payload("MSFT"), payload(price=-1), payload(price=float("nan")),
                    payload(price=True), payload(when=NOW + timedelta(minutes=1)),
                    {"symbol": "AAPL", "trade": {"p": 4, "t": "2026-12-18T16:00:00"}}):
            with self.assertRaises(MarketError):
                parse_trade(raw, "AAPL", NOW)

    def test_missing_provider_keys_never_fabricates_price(self):
        r = invoke(build_app(ENV, MarketService(AlpacaData(None, None))))
        self.assertEqual(r["status"], 503)
        self.assertEqual(r["body"]["error"], "provider_not_configured")
        self.assertNotIn("price", r["body"])

    def test_rate_limit(self):
        for i in range(60):
            self.service.latest(f"T{i}")
        self.assertEqual(invoke(self.app, query="symbol=T99")["status"], 429)
        self.tick = 60
        self.assertEqual(invoke(self.app, query="symbol=T99")["status"], 200)

    def test_read_only(self):
        self.assertEqual(invoke(self.app, method="POST")["status"], 405)
        self.assertEqual(invoke(self.app, path="/api/orders")["status"], 404)

    def test_provider_uses_only_data_endpoint_and_auth_headers(self):
        class Opener:
            def open(inner, request, timeout):
                self.assertEqual(request.full_url, "https://data.alpaca.markets/v2/stocks/BRK.B/trades/latest?feed=iex&currency=USD")
                self.assertEqual(request.get_header("Apca-api-key-id"), "test-key")
                self.assertEqual(request.get_header("Apca-api-secret-key"), "test-secret")
                self.assertNotIn("test-secret", request.full_url)
                return io.BytesIO(json.dumps(payload("BRK.B")).encode())
        self.assertEqual(AlpacaData("test-key", "test-secret", Opener()).latest_trade("BRK.B")["symbol"], "BRK.B")

    def test_provider_error_redacted_and_no_fake_price(self):
        class Opener:
            def open(inner, request, timeout):
                raise HTTPError(request.full_url, 403, "secret error", None, None)
        app = build_app(ENV, MarketService(AlpacaData("test-key", "test-secret", Opener())))
        r = invoke(app)
        self.assertEqual(r["status"], 503)
        self.assertEqual(r["body"]["error"], "provider_access_denied")
        self.assertNotIn("secret", json.dumps(r["body"]))
        self.assertNotIn("price", r["body"])

if __name__ == "__main__":
    unittest.main()
