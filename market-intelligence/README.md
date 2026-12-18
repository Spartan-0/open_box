# Open Box · Market Intelligence Lab

A reproducible, **paper-only research project** for learning time-series analysis, ML, news features, data ingestion, and risk management. No brokerage, API keys, real orders, or personal financial information. Starts with a virtual $100.

## Start here (phone friendly)

- Read the [generated demo report](DEMO_REPORT.md). It uses entirely synthetic data, so its results say nothing about real market performance.
- Open the repository's **Actions** tab, select **Open Box Market Lab**, choose **Run workflow**, and leave the ticker field blank for Demo mode. The report is shown in the run summary and the detailed JSON/trade ledger is attached as an artifact. For historical-price research enter one supported ticker in the optional field. Manual execution supports a historical ticker and recent headlines; project-file changes trigger offline synthetic CI. This is not a trading service.
- No real payment or brokerage account is required.

## What it does

1. Validate dated OHLCV CSV data; optionally download adjusted historical prices on demand.
2. Generate trailing price-return, moving-average, volatility and optional news-sentiment features.
3. Train an inspectable logistic regression on the earlier 70% of sessions, with train-only scaling and a two-day target boundary purge.
4. Evaluate the frozen model on the final 30% of sessions; execute hypothetical rebalances at the next open, never at the price used to create a signal.
5. Compare a model strategy with a moving-average baseline and same-asset buy-and-hold; report virtual value, returns, closing drawdown, rebalances, equity and prediction journal.
6. Apply a 25% target allocation limit, no leverage or shorting, modeled costs (15 bps per side), and a drawdown-triggered trading halt (not a guaranteed loss limit).

The classification target is whether the next session open to the following session open increases. The predicted probability is an uncalibrated model score. The news feature is a simple lexical baseline, using only headlines from dates prior to the signal date (US Eastern time). It is not an LLM or a complete news service.

## Dynamic watchlist research

The optional `symbols` workflow input accepts **1–8 arbitrary supported ticker symbols** (e.g. `MSFT,AAPL,SPY`, examples only). If blank, it uses the single ticker or synthetic demo. The price provider supplies adjusted daily history; the scanner conservatively excludes today's potentially unfinished session. It computes trailing 20/60/200-session returns, moving-average alignment, annualized volatility and closing drawdown. These are descriptive research metrics, not forecasts or picks. Unsupported or insufficiently covered symbols are shown as unavailable. For a live watchlist, optional recent news is also tagged per symbol with source links, timestamps and explicit availability status; publication dates must precede collection time. The browser can query imported event tags, not independently verified events.

```bash
python scan_market.py --symbols MSFT,AAPL,SPY --demo --out output/scan/trend_report.json
python scan_market.py --symbols MSFT,AAPL,SPY --news --out output/scan/trend_report.json
```

The provider is optional and intended for personal research (see [yfinance terms notice](https://ranaroussi.github.io/yfinance/)); do not redistribute licensed data. No raw OHLCV or news articles are committed. The website accepts a local `trend_report.json` import for querying any symbols in that report, without uploading it. The GitHub Pages site has no credentials or real-time licensed market feed. A licensed data source and access-controlled backend are needed before providing live public quotes.

## Run locally

Python 3.11+; no dependencies for the offline demo.

```bash
cd market-intelligence
python -m unittest -v
python market_lab.py --demo --out output/demo
```

To test real historical data, provide a sorted CSV with columns `date,open,high,low,close,volume` (ISO dates, at least 160 sessions). Use a consistent adjusted-price convention, with positive valid OHLC prices.

```bash
python market_lab.py --prices data/example.csv --out output/history
```

Optional provider download (network/service availability and its terms apply; optional and not tested with live network in the initial setup):

```bash
python -m pip install -r requirements-market.txt
python fetch_prices.py NVDA --period 5y --out data/NVDA.csv
python market_lab.py --prices data/NVDA.csv --out output/NVDA
```

NVDA is a research example, not a purchase recommendation. The downloadable data is adjusted historical data from an external source; the user must verify it. Real corporate actions and point-in-time data revisions need more rigorous handling before further research.

## Company dependency graph and website chatbot (v2)
 
- The [knowledge graph](knowledge_graph.json) starts with evidenced NVIDIA supply, technology and competitor relationships, plus separately marked illustrative material and customer categories. The source is the 2026 Form 10-K, dated at its public filing time. It is not a comprehensive or live supplier map.
- The shared JavaScript engine explores bounded direct and indirect relationships, filters documented edges by source availability, and labels scenario effects as hypothetical. It does not invent relationship sizes, correlations, event outcomes, or stock probabilities.
- Run `node --test test_market_graph.mjs` and `node graph_report.mjs NVDA "" output/graph-demo` with Node 22+. The website extension uses the same graph/engine entirely in the browser.
- For historical-ticker workflow runs, the optional provider also attempts recent-news retrieval; headlines are tagged for contract, regulatory, supply, management, earnings and other scenarios. The workflow publishes derived categories and source URLs in the research report, not article text. The latest feed is NOT automatically used for historical ML or published as a live website news feed.
- To use the website, ask its existing Open Box Assistant **"Who supplies NVIDIA?"**, **"What if NVIDIA CEO resigns?"** or **"What if TSMC has a supply disruption?"**. It queries the starter graph and uses the original answers for other site questions. Source links are included; no API keys are required.
- Next research milestone: collect verified, timestamped historical events and point-in-time relationship data, then perform matched event studies with market/sector benchmarks. Only after out-of-sample evidence would graph features enter the historical model.

## News and financial statements

Provide a CSV with `published_at,headline` (timestamps must include an offset or Z). Only headlines known before the given date enter the simple lexicon feature. Use news for the same asset, do not mix unrelated tickers, verify publication times and avoid later edits.

```bash
python market_lab.py --prices data/NVDA.csv --news data/news.csv --out output/with-news
```

The SEC adapter downloads public filings metadata and company facts when run locally with a descriptive `SEC_USER_AGENT` environment variable containing a genuine contact email. Data stays local; this adapter deliberately does not turn raw facts into model inputs yet, because historical statements can be restated.

```bash
python fetch_sec.py 1045810 --out data/sec
```

SEC documentation: https://www.sec.gov/search-filings/edgar-application-programming-interfaces

## Research standards and next milestones

- The first demo is a historical simulation, not a forward paper portfolio.
- A real research study should use a broad, survivorship-aware universe, verified point-in-time prices and filings, walk-forward retraining across different market regimes, independent holdout data, and a broad-market benchmark at risk-matched exposure.
- Use the [forward-only paper journal template](PAPER_JOURNAL.md) after historical evaluation. Timestamp and freeze assumptions before observing outcomes.
- News and SEC data features need validated historical availability and better semantic analysis; the project intentionally begins with a transparent baseline.
- Evaluate risk and costs before considering any strategy. No future profit is guaranteed and no model result is advice to buy or sell securities or crypto. Never fund experiments with loans or essential savings.

No real trading is implemented or planned for this educational version.

## Exchange API adapter — Taiwan (automatic daily data)

The browser chatbot can query the Taiwan Stock Exchange's open after-market datasets for Wistron (3231.TW), Foxconn (2317.TW) and other explicitly supplied TWSE symbols. The direct query uses official open-data APIs; if the browser cannot access them, the workflow refreshes an attributed public fallback snapshot in the separate `market-data-cache` branch on weekdays after the Taiwan market closes. This is **daily close data, not live tick data**. The displayed trading date and delivery method are explicit. Missing/invalid values are withheld; prices are not recommendations.

Sources and terms: https://data.gov.tw/en/datasets/11548 and https://data.gov.tw/en/datasets/11764 (Open Government Data License v1.0). The public snapshot contains only this open data. For broader real-time data, use an authorized provider such as a private US quote subscription/API key, kept server-side. Never embed a key in a public webpage; do not redistribute licensed quotes without permission. 
