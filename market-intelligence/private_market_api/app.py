"""Single-user, read-only US equity market data API (no trading operations)."""
from __future__ import annotations

import base64
import binascii
from collections import OrderedDict, deque
from datetime import datetime, timezone
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import re
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parent
SYMBOL = re.compile(r"[A-Z][A-Z0-9]{0,9}(?:[.\-][A-Z0-9]{1,5})?", re.ASCII)
UTC = timezone.utc
MAX_CACHE = 256
CACHE_SECONDS = 15
RECENT_SECONDS = 120
REQUESTS_PER_MINUTE = 60


class MarketError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


class NoRedirect(HTTPRedirectHandler):
    """Never forward credential headers to a redirected host."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def now_utc():
    return datetime.now(UTC)


def normalize_symbol(value):
    if not isinstance(value, str) or not SYMBOL.fullmatch(value.strip().upper()):
        raise MarketError(400, "invalid_symbol", "Enter a US ticker, e.g. AAPL or BRK.B.")
    return value.strip().upper()


def parse_trade(payload, symbol, current_time):
    """Reject malformed observations rather than create a synthetic quote."""
    try:
        if payload.get("symbol") != symbol:
            raise ValueError("Unexpected symbol")
        raw = payload["trade"]
        price = raw["p"]
        if isinstance(price, bool) or not isinstance(price, (int, float)):
            raise ValueError("Invalid price")
        if not math.isfinite(price) or price <= 0:
            raise ValueError("Invalid price")
        timestamp = datetime.fromisoformat(raw["t"].replace("Z", "+00:00"))
        if timestamp.tzinfo is None:
            raise ValueError("Missing time zone")
        timestamp = timestamp.astimezone(UTC)
        if (timestamp - current_time).total_seconds() > 5:
            raise ValueError("Future trade")
        if payload.get("currency", "USD") != "USD":
            raise ValueError("Unexpected currency")
        return {
            "symbol": symbol, "price": price, "currency": "USD",
            "price_type": "last_eligible_trade",
            "provider": "Alpaca", "feed": "IEX",
            "coverage": "IEX only; not consolidated US market prices",
            "trade_timestamp": timestamp.isoformat(),
            "exchange_code": raw.get("x") if isinstance(raw.get("x"), str) else None,
        }
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        raise MarketError(502, "invalid_provider_data", "Provider returned an invalid trade observation.") from None


class AlpacaData:
    def __init__(self, key, secret, opener=None):
        self.key, self.secret = key, secret
        self.opener = opener or build_opener(NoRedirect())

    def latest_trade(self, symbol):
        if not self.key or not self.secret:
            raise MarketError(503, "provider_not_configured", "Private market-data credentials have not been configured.")
        symbol = normalize_symbol(symbol)
        url = f"https://data.alpaca.markets/v2/stocks/{quote(symbol, safe='')}/trades/latest?feed=iex&currency=USD"
        request = Request(url, headers={
            "APCA-API-KEY-ID": self.key, "APCA-API-SECRET-KEY": self.secret,
            "Accept": "application/json", "User-Agent": "OpenBoxPrivateMarket/1.0",
        })
        try:
            with self.opener.open(request, timeout=8) as response:
                body = response.read(65537)
                if len(body) > 65536:
                    raise ValueError("Oversized upstream response")
                return json.loads(body)
        except HTTPError as exc:
            if exc.code == 429:
                raise MarketError(429, "provider_rate_limit", "Provider rate limit reached. Try again later.") from None
            if exc.code in (401, 403):
                raise MarketError(503, "provider_access_denied", "Market-data credentials or feed permission need attention.") from None
            if exc.code == 404:
                raise MarketError(404, "trade_unavailable", "No trade is available for this ticker on IEX.") from None
            raise MarketError(502, "provider_unavailable", "Market-data provider could not fulfill the request.") from None
        except (URLError, OSError, ValueError):
            raise MarketError(502, "provider_unavailable", "Market-data provider could not fulfill the request.") from None


class MarketService:
    """Bounded global per-process cache and upstream rate limiter."""
    def __init__(self, provider, clock=time.monotonic, wall_clock=now_utc):
        self.provider, self.clock, self.wall_clock = provider, clock, wall_clock
        self.cache, self.requests = OrderedDict(), deque()
        self.lock = threading.Lock()

    def latest(self, symbol):
        symbol = normalize_symbol(symbol)
        with self.lock:
            tick = self.clock()
            cached = self.cache.get(symbol)
            if cached and tick - cached[0] < CACHE_SECONDS:
                self.cache.move_to_end(symbol)
                quote_data = cached[1]
                delivery = "cache"
            else:
                while self.requests and tick - self.requests[0] >= 60:
                    self.requests.popleft()
                if len(self.requests) >= REQUESTS_PER_MINUTE:
                    raise MarketError(429, "local_rate_limit", "Request limit reached. Please try again shortly.")
                self.requests.append(tick)
                quote_data = parse_trade(self.provider.latest_trade(symbol), symbol, self.wall_clock())
                quote_data["fetched_at"] = self.wall_clock().isoformat()
                self.cache[symbol] = (self.clock(), quote_data)
                self.cache.move_to_end(symbol)
                while len(self.cache) > MAX_CACHE:
                    self.cache.popitem(last=False)
                delivery = "provider"
            checked = self.wall_clock()
            age = max(0, (checked - datetime.fromisoformat(quote_data["trade_timestamp"])).total_seconds())
            return {**quote_data, "checked_at": checked.isoformat(), "delivery": delivery,
                    "age_seconds": int(age),
                    "freshness": "recent_trade" if age <= RECENT_SECONDS else "stale_trade",
                    "freshness_threshold_seconds": RECENT_SECONDS,
                    "note": "Last eligible IEX trade, not a bid/ask, consolidated quote, or trading recommendation. Updates depend on trade activity and market hours."}


STATUS = {200: "OK", 400: "Bad Request", 401: "Unauthorized", 404: "Not Found",
          405: "Method Not Allowed", 429: "Too Many Requests", 502: "Bad Gateway",
          503: "Service Unavailable"}
SECURITY_HEADERS = [
    ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "no-referrer"), ("X-Frame-Options", "DENY"),
    ("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"),
]


def response(start, status, body, content_type="application/json; charset=utf-8", extra=()):
    data = json.dumps(body, allow_nan=False).encode() if isinstance(body, dict) else body
    start(f"{status} {STATUS[status]}", [("Content-Type", content_type), ("Content-Length", str(len(data))), *SECURITY_HEADERS, *extra])
    return [data]


def build_app(environment=None, service=None):
    env = os.environ if environment is None else environment
    user = env.get("MARKET_APP_USERNAME", "")
    password = env.get("MARKET_APP_PASSWORD", "")
    configured = bool(user and ":" not in user and len(password) >= 20)
    expected = hashlib.sha256(f"{user}:{password}".encode()).digest()
    market = service or MarketService(AlpacaData(env.get("ALPACA_API_KEY_ID"), env.get("ALPACA_API_SECRET_KEY")))
    assets = {"/": ("index.html", "text/html; charset=utf-8"),
              "/app.js": ("app.js", "application/javascript; charset=utf-8"),
              "/style.css": ("style.css", "text/css; charset=utf-8")}

    def app(environ, start):
        path, method = environ.get("PATH_INFO", ""), environ.get("REQUEST_METHOD", "")
        if method != "GET":
            return response(start, 405, {"error": "method_not_allowed"}, extra=(("Allow", "GET"),))
        if path == "/healthz":
            return response(start, 200 if configured else 503, {"status": "up" if configured else "not_configured"})
        if not configured:
            return response(start, 503, {"error": "private_access_not_configured"})
        try:
            auth = environ.get("HTTP_AUTHORIZATION", "")
            scheme, encoded = auth.split(" ", 1)
            if scheme.lower() != "basic" or len(encoded) > 4096:
                raise ValueError()
            supplied = hashlib.sha256(base64.b64decode(encoded, validate=True)).digest()
            valid = hmac.compare_digest(expected, supplied)
        except (ValueError, binascii.Error):
            valid = False
        if not valid:
            return response(start, 401, {"error": "private_access_required"},
                            extra=(("WWW-Authenticate", 'Basic realm="Open Box Private Market", charset="UTF-8"'),))
        if path in assets:
            filename, content_type = assets[path]
            return response(start, 200, (ROOT / filename).read_bytes(), content_type)
        if path != "/api/quote":
            return response(start, 404, {"error": "not_found"})
        try:
            query = parse_qs(environ.get("QUERY_STRING", ""), keep_blank_values=True, max_num_fields=3)
            if set(query) != {"symbol"} or len(query["symbol"]) != 1:
                raise MarketError(400, "invalid_query", "Provide exactly one symbol parameter.")
            return response(start, 200, market.latest(query["symbol"][0]))
        except ValueError:
            return response(start, 400, {"error": "invalid_query"})
        except MarketError as exc:
            return response(start, exc.status, {"error": exc.code, "message": exc.message})
    return app


application = build_app()

if __name__ == "__main__":
    from wsgiref.simple_server import make_server
    # Developer only: loopback HTTP; use a TLS-terminating host in production.
    with make_server("127.0.0.1", 8080, application) as server:
        server.serve_forever()
