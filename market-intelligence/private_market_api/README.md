# Open Box private US market-data API

A single-user research service separate from the public GitHub Pages site. Pulls a live-feed last eligible trade on demand for an arbitrary supported US stock/ETF ticker. The UI can optionally poll every 15 seconds. It is not a full-exchange consolidated feed, streaming all symbols, a portfolio tracker or a trade executor.

## Feed and permission

Alpaca Basic's free real-time equities feed is IEX only. Some tickers may have old or absent IEX trades; exchanges' consolidated prices may differ. Use only for your own research consistent with your account's market-data agreement, including display and usage rights. Do not redistribute quotes or place provider keys in client code. Use paper-environment credentials if available and entitled to market data; this app never calls trading endpoints. No subscription, brokerage funding, or order is required by this code.

- [Alpaca data coverage](https://docs.alpaca.markets/us/docs/about-market-data-api)
- [Latest trade endpoint](https://docs.alpaca.markets/us/reference/stocklatesttradesingle-1)

## Run locally

From this directory, set four environment variables in your own terminal or trusted secrets manager (see .env.example; it is documentation, not automatically loaded). Generate a unique random password at least 20 characters long. Do not paste keys in chats, commits, URLs, or scripts. Run `python app.py` for loopback-only development and open http://127.0.0.1:8080; enter the private app username/password, not the provider credentials. Local development is HTTP only on loopback.

## Host securely

Use a separate service with root directory `market-intelligence/private_market_api`, Dockerfile build, one replica and one worker, secret environment variables `MARKET_APP_USERNAME`, `MARKET_APP_PASSWORD`, `ALPACA_API_KEY_ID`, `ALPACA_API_SECRET_KEY`. Health check: `/healthz`. It only checks whether app authentication is configured, not provider connectivity. Require HTTPS on the public-facing edge, disable CDN/cache for all routes, and never expose the backend directly over plain HTTP. Configure spend caps/idle sleep if available, and confirm costs before deploying. No credentials need to be committed. Use a strong unique password and rotate it if exposed. Do not enable shared/public access.

## Contract

- `GET /` private, mobile-friendly research UI.
- `GET /api/quote?symbol=AAPL` private JSON with actual last trade price (USD), trade timestamp, provider/feed, retrieval/check timestamps, delivery and age-based freshness. A trade older than 120 seconds is marked stale, not live. Market activity may be sparse or closed. This is a recent-trade indicator, not an exchange-session calendar.
- `GET /healthz` unauthenticated minimal status; 503 if private credentials are not configured.
- Missing/invalid authorization: 401; invalid symbol/query: 400; provider/permission/unavailability: 404/429/502/503. No simulated or fabricated fallback.

The service caches observations for 15 seconds; its 60 provider requests/minute limiter/cache apply per single process and reset on restart. Never scale replicas without a shared limiter. All data responses are protected and not browser/CDN cached. Provider errors are sanitized. No CORS or public website integration. The eventual private chatbot can call the protected same-origin API; never hardcode this app's access password in public pages.

## Tests

From `market-intelligence`: `python -m unittest test_private_market_api -v`. Tests use synthetic provider fixtures solely to exercise parsing/failure behavior, never as user-facing data. Live connectivity requires configured, authorized provider credentials.
