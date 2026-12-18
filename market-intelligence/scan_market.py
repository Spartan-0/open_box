"""Multi-symbol historical trend research. No recommendations, prediction claims or orders."""
from __future__ import annotations
import argparse, json, math, statistics
from datetime import date, datetime, timezone
from pathlib import Path
from market_lab import Bar, demo_bars, read_bars, write_bars
from fetch_news import TICKER, collect, event_context

def parse_symbols(value):
    symbols=list(dict.fromkeys(s.strip().upper() for s in value.split(",") if s.strip()))
    if not 1<=len(symbols)<=8 or any(TICKER.fullmatch(s) is None for s in symbols):
        raise ValueError("Provide 1–8 comma-separated supported stock/ETF symbols.")
    return symbols

def describe(symbol,bars):
    if len(bars)<201: raise ValueError("Need at least 201 completed daily bars.")
    closes=[b.close for b in bars]
    returns=[b/a-1 for a,b in zip(closes,closes[1:])]
    def ret(n): return round(100*(closes[-1]/closes[-n-1]-1),2)
    def ma(n): return statistics.mean(closes[-n:])
    a,b,c=ma(20),ma(50),ma(200)
    trend="positive alignment" if closes[-1]>a>b>c else "negative alignment" if closes[-1]<a<b<c else "mixed alignment"
    peak=closes[-61]; drawdown=0.0
    for x in closes[-61:]:
        peak=max(peak,x)
        drawdown=max(drawdown,1-x/peak)
    return {"ticker":symbol,"as_of":bars[-1].day.isoformat(),"observations":len(bars),
            "return_20d_pct":ret(20),"return_60d_pct":ret(60),"return_200d_pct":ret(200),
            "volatility_60d_annualized_pct":round(statistics.stdev(returns[-60:])*math.sqrt(252)*100,2),
            "drawdown_60d_pct":round(drawdown*100,2),"trend":trend,
            "note":"Trailing descriptive statistics; not a forecast or recommendation."}

def download(symbol):
    import yfinance as yf
    data=yf.Ticker(symbol).history(period="2y",interval="1d",auto_adjust=True,actions=False)
    if data.empty: raise ValueError("No data returned")
    # Conservatively omit today's exchange-local bar because it may be incomplete.
    cutoff=datetime.now(data.index.tz).date() if data.index.tz else datetime.now(timezone.utc).date()
    bars=[Bar(idx.date(),float(row.Open),float(row.High),float(row.Low),float(row.Close),float(row.Volume))
          for idx,row in data.iterrows() if idx.date()<cutoff]
    if any(not all(math.isfinite(x) and x>0 for x in (b.open,b.high,b.low,b.close)) for b in bars):
        raise ValueError("Incomplete price data")
    return bars

def scan(symbols,loader,source):
    entries=[];errors=[]
    for symbol in symbols:
        try: entries.append(describe(symbol,loader(symbol)))
        except Exception as err:
            errors.append({"ticker":symbol,"error_type":type(err).__name__,"note":"Unavailable or insufficient data; no estimate made."})
    return {"schema_version":1,"kind":"open-box-trend-research",
            "source":source,"generated_at":datetime.now(timezone.utc).isoformat(),
            "rows":entries,"errors":errors,
            "disclaimer":"Past performance only. Trend measures do not establish future returns. No recommendation, live price or real trading."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--symbols",required=True)
    p.add_argument("--demo",action="store_true")
    p.add_argument("--news",action="store_true",help="Collect recent metadata for each live symbol; not historical model inputs.")
    p.add_argument("--prices-dir",type=Path)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try: symbols=parse_symbols(a.symbols)
    except ValueError as err: p.error(str(err))
    if a.demo and a.prices_dir: p.error("Select one input mode")
    if a.demo: loader=lambda symbol:demo_bars(); source="SYNTHETIC DEMO — same generated series for all symbols"
    elif a.prices_dir: loader=lambda symbol:read_bars(a.prices_dir/(symbol+".csv")); source="User-provided historical OHLCV CSV"
    else: loader=download; source="Yahoo Finance via yfinance — personal research, adjusted daily history"
    results=scan(symbols,loader,source)
    if a.news and not a.demo and not a.prices_dir:
        for row in results["rows"]:
            row["news_context"]=event_context(collect(row["ticker"]))
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(results,indent=2)+"\n")
    print(f"Computed {len(results['rows'])} symbol reports; {len(results['errors'])} unavailable. Research-only report: {a.out}")
    if not results["rows"]: raise SystemExit(1)
if __name__=="__main__": main()
