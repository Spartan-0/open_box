"""Optional, historical OHLCV download. No credentials or orders."""
import argparse
from pathlib import Path
from market_lab import Bar, write_bars, read_bars

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ticker")
    p.add_argument("--period", default="5y", choices=["2y", "5y", "10y"])
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    import yfinance as yf
    # The provider must be accessible and its terms must permit your usage.
    df = yf.Ticker(a.ticker).history(period=a.period, interval="1d", auto_adjust=True, actions=False)
    if df.empty:
        raise RuntimeError("No data returned; check ticker, availability, and provider restrictions.")
    bars = [Bar(idx.date(), float(row.Open), float(row.High), float(row.Low), float(row.Close), float(row.Volume))
            for idx, row in df.iterrows()]
    write_bars(a.out, bars)
    read_bars(a.out)
    print(f"Saved and validated {len(bars)} adjusted daily bars to {a.out}")

if __name__ == "__main__":
    main()
