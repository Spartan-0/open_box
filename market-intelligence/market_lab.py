"""Offline, educational market research. No broker integrations or real orders."""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import statistics
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
ET = ZoneInfo("America/New_York")
WARMUP = 30


@dataclass(frozen=True)
class Bar:
    day: date
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(frozen=True)
class News:
    published: datetime
    headline: str


def read_bars(path: Path) -> list[Bar]:
    with path.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    bars = []
    for row in rows:
        b = Bar(date.fromisoformat(row["date"]), *(float(row[k]) for k in ("open", "high", "low", "close", "volume")))
        prices = (b.open, b.high, b.low, b.close)
        if not all(math.isfinite(x) and x > 0 for x in prices) or not math.isfinite(b.volume) or b.volume < 0:
            raise ValueError(f"Invalid prices or volume: {b.day}")
        if not b.low <= min(b.open, b.close) <= max(b.open, b.close) <= b.high:
            raise ValueError(f"Inconsistent OHLC: {b.day}")
        if bars and b.day <= bars[-1].day:
            raise ValueError("Dates must be unique and strictly increasing.")
        bars.append(b)
    if len(bars) < 160:
        raise ValueError("Provide at least 160 trading sessions.")
    return bars


def write_bars(path: Path, bars: list[Bar]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        w = csv.writer(stream)
        w.writerow(("date", "open", "high", "low", "close", "volume"))
        for b in bars:
            w.writerow((b.day.isoformat(), *(f"{x:.6f}" for x in (b.open, b.high, b.low, b.close, b.volume))))


def demo_bars(n: int = 420) -> list[Bar]:
    """Deterministic synthetic prices, not actual market or historical returns."""
    rng = random.Random(42)
    day, close, rows = date(2024, 1, 2), 100.0, []
    while len(rows) < n:
        if day.weekday() < 5:
            regime = (0.0015, -0.002, 0.0002, 0.001)[(len(rows) // 105) % 4]
            op = close * math.exp(rng.gauss(0, 0.004))
            close = op * math.exp(rng.gauss(regime, 0.012))
            high = max(op, close) * (1 + rng.uniform(0, 0.012))
            low = min(op, close) * (1 - rng.uniform(0, 0.012))
            rows.append(Bar(day, op, high, low, close, rng.randint(100000, 1500000)))
        day += timedelta(days=1)
    return rows


def read_news(path: Path | None) -> list[News]:
    if path is None:
        return []
    rows = []
    with path.open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            ts = datetime.fromisoformat(row["published_at"].replace("Z", "+00:00"))
            if ts.tzinfo is None:
                raise ValueError("News timestamps must contain a time zone.")
            rows.append(News(ts, row["headline"]))
    return sorted(rows, key=lambda n: n.published)


def sentiment(news: list[News], signal_day: date) -> float:
    """Simple lexical baseline. Only prior local dates are eligible (conservative)."""
    import re
    positive = {"beat", "growth", "upgrade", "profit", "record", "expansion"}
    negative = {"miss", "loss", "downgrade", "layoffs", "decline", "lawsuit"}
    scores = []
    for n in news:
        d = n.published.astimezone(ET).date()
        if signal_day - timedelta(days=7) <= d < signal_day:
            words = set(re.findall(r"[a-z]+", n.headline.lower()))
            scores.append(len(words & positive) - len(words & negative))
    return statistics.mean(scores) if scores else 0.0


def features(bars: list[Bar], i: int, news: list[News]) -> list[float]:
    if i < WARMUP:
        raise ValueError("Insufficient trailing history.")
    closes = [b.close for b in bars[i-WARMUP:i+1]]
    returns = [closes[j] / closes[j-1] - 1 for j in range(1, len(closes))]
    return [closes[-1] / closes[-2] - 1, closes[-1] / closes[-6] - 1,
            closes[-1] / closes[-21] - 1,
            statistics.mean(closes[-10:]) / statistics.mean(closes[-30:]) - 1,
            statistics.pstdev(returns[-10:]),
            sentiment(news, bars[i].day)]


def sigmoid(x: float) -> float:
    # Stable on large inputs.
    x = max(-35.0, min(35.0, x))
    return 1.0 / (1.0 + math.exp(-x))


@dataclass
class Model:
    mean: list[float]
    scale: list[float]
    weights: list[float]
    bias: float

    def predict(self, x: list[float]) -> float:
        return sigmoid(self.bias + sum(w * (a - m) / s for w, a, m, s in zip(self.weights, x, self.mean, self.scale)))


def fit(rows: list[tuple[list[float], int]], epochs: int = 250) -> Model:
    """Small, transparent logistic regression with train-only scaling and L2 penalty."""
    if not rows or len({y for _, y in rows}) < 2:
        raise ValueError("Training data must contain both outcome classes.")
    cols = list(zip(*(x for x, _ in rows)))
    mean = [statistics.mean(c) for c in cols]
    scale = [statistics.pstdev(c) or 1.0 for c in cols]
    scaled = [([(a-m)/s for a, m, s in zip(x, mean, scale)], y) for x, y in rows]
    w, bias = [0.0] * len(mean), 0.0
    for _ in range(epochs):
        dw, db = [0.0] * len(w), 0.0
        for x, y in scaled:
            err = sigmoid(bias + sum(a*b for a, b in zip(w, x))) - y
            db += err
            for j, a in enumerate(x):
                dw[j] += err * a
        bias -= 0.08 * db / len(rows)
        w = [a - 0.08 * (g/len(rows) + 0.03*a) for a, g in zip(w, dw)]
    return Model(mean, scale, w, bias)


def train_rows(bars: list[Bar], split: int, news: list[News]) -> list[tuple[list[float], int]]:
    # Feature at close t, target open(t+1) to open(t+2).
    # Strictly exclude training labels whose ending timestamp enters the test period.
    return [(features(bars, i, news), int(bars[i+2].open > bars[i+1].open))
            for i in range(WARMUP, split-2)]


def drawdown(values: list[float]) -> float:
    peak, worst = 0.0, 0.0
    for value in values:
        peak = max(peak, value)
        if peak > 0:
            worst = max(worst, 1 - value / peak)
    return worst


def simulate(bars: list[Bar], start: int, weights: dict[int, float], *, initial: float = 100.0,
             cap: float = 0.25, cost_bps: float = 15.0, circuit_breaker: float | None = 0.10) -> dict:
    """Rebalance at next open; long-only cash account, fractional shares, no brokerage."""
    if initial <= 0 or not 0 < cap <= 1 or not 0 <= cost_bps < 10000 or (circuit_breaker is not None and not 0 < circuit_breaker < 1):
        raise ValueError("Invalid simulation parameters.")
    cash, shares, peak = initial, 0.0, initial
    fee_rate, frozen, turnover = cost_bps/10000, False, 0.0
    equity, trades = [], []
    for i in range(start, len(bars)):
        b = bars[i]
        before = cash + shares * b.open
        target = 0.0 if frozen else min(cap, max(0.0, weights.get(i, 0.0)))
        desired = before * target / b.open
        delta = desired - shares
        if delta > 0:
            # Include modeled trading cost when sizing purchases.
            delta = min(delta, cash / (b.open * (1 + fee_rate)))
        else:
            delta = max(delta, -shares)
        if abs(delta * b.open) >= 0.005:
            notional = delta * b.open
            fee = abs(notional) * fee_rate
            cash -= notional + fee
            shares += delta
            turnover += abs(notional)
            trades.append({"date": b.day.isoformat(), "side": "BUY" if delta > 0 else "SELL",
                           "virtual_shares": round(abs(delta), 8), "notional": round(abs(notional), 4),
                           "modeled_cost": round(fee, 4)})
        cash = max(0.0, cash)  # only removes floating-point noise; sizing prevents borrowing.
        value = cash + shares * b.close
        peak = max(peak, value)
        if circuit_breaker is not None and 1 - value/peak >= circuit_breaker:
            frozen = True  # exit at next modeled open, not today's close.
        equity.append({"date": b.day.isoformat(), "equity": round(value, 6), "cash": round(cash, 6),
                       "virtual_shares": round(shares, 8), "frozen": frozen})
    end_value = equity[-1]["equity"]
    return {"initial": initial, "final_equity": end_value,
            "return_pct": (end_value / initial - 1) * 100,
            "max_drawdown_pct": 100 * drawdown([initial] + [p["equity"] for p in equity]),
            "turnover": round(turnover, 4), "trade_count": len(trades),
            "circuit_breaker_triggered": frozen, "equity": equity, "trades": trades}


def run(bars: list[Bar], news: list[News], *, initial: float = 100, cap: float = 0.25,
        threshold: float = 0.55, cost_bps: float = 15) -> dict:
    if not 0.5 <= threshold <= 1:
        raise ValueError("Threshold must be between 0.50 and 1.")
    split = int(len(bars) * 0.70)
    training = train_rows(bars, split, news)
    model = fit(training)
    ai, trend, journal = {}, {}, []
    correct, evaluated = 0, 0
    for i in range(split, len(bars)):
        t = i - 1  # only preceding close is known at execution.
        x = features(bars, t, news)
        probability = model.predict(x)
        ai[i] = cap if probability >= threshold else 0.0
        trend[i] = cap if x[3] > 0 else 0.0
        if i + 1 < len(bars):
            correct += int((probability >= 0.5) == (bars[i+1].open > bars[i].open))
            evaluated += 1
        journal.append({"signal_date": bars[t].day.isoformat(), "execution_date": bars[i].day.isoformat(),
                        "estimated_probability": round(probability, 6), "target_weight": ai[i]})
    common = dict(initial=initial, cap=cap, cost_bps=cost_bps)
    # Same asset, same test period, same cost model; different risk exposure by design.
    bench = simulate(bars, split, {i: 1.0 for i in range(split, len(bars))}, initial=initial, cap=1,
                     cost_bps=cost_bps, circuit_breaker=None)
    return {"train_through": bars[split-1].day.isoformat(), "test_from": bars[split].day.isoformat(),
            "test_to": bars[-1].day.isoformat(), "training_examples": len(training),
            "classification_accuracy_pct": 100*correct/evaluated if evaluated else None,
            "parameters": {"initial": initial, "allocation_cap": cap, "probability_threshold": threshold,
                           "cost_bps": cost_bps, "drawdown_circuit_breaker": 0.10},
            "model": {"weights": model.weights, "bias": model.bias},
            "strategies": {"logistic_model": simulate(bars, split, ai, **common),
                           "moving_average": simulate(bars, split, trend, **common),
                           "buy_and_hold_same_asset": bench},
            "prediction_journal": journal}


def report(result: dict, source: str) -> str:
    p = result["parameters"]
    rows = ["# Open Box Market Intelligence — research report", "",
            f"**Data:** {source}", "",
            "**Historical simulation only. No live trades, signals, or investment recommendations.**", "",
            f"Training ended {result['train_through']}; held-out evaluation {result['test_from']} to {result['test_to']}.",
            f"Virtual capital: ${p['initial']:.2f}; target exposure cap: {p['allocation_cap']:.0%}; modeled trading costs are charged per side at {p['cost_bps']} bps.",
            f"Model directional accuracy on completed held-out labels: {result['classification_accuracy_pct']:.1f}% ({result['training_examples']} training examples).",
            "", "| Strategy | Final virtual value | Return | Max closing drawdown | Rebalances |",
            "|---|---:|---:|---:|---:|"]
    for name, s in result["strategies"].items():
        rows.append(f"| {name.replace('_',' ').title()} | ${s['final_equity']:.2f} | {s['return_pct']:.2f}% | {s['max_drawdown_pct']:.2f}% | {s['trade_count']} |")
    rows.extend(["", "The benchmark is buy-and-hold of the same input asset, not a broad-market index. It uses 100% exposure and no circuit breaker; comparisons are not risk-adjusted.",
                 "The model is frozen before testing. Its scores are uncalibrated estimates, not guarantees. Signals use prior closing data and modeled fills at the next session open.",
                 "Fractional shares, daily bars and cost estimates simplify execution. Taxes, liquidity, spreads beyond estimated costs, intraday drawdown, and price gaps are not fully modeled. A 10% drawdown halt exits at a subsequent open and cannot guarantee a maximum loss.",
                 "No inference about real profitability can be made from synthetic data. Test historical data across multiple regimes before evaluating any hypothesis.", ""])
    return "\n".join(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="Use synthetic, deterministic data.")
    source.add_argument("--prices", type=Path, help="User-supplied daily OHLCV CSV.")
    parser.add_argument("--news", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "output")
    parser.add_argument("--capital", type=float, default=100)
    args = parser.parse_args()
    bars = demo_bars() if args.demo else read_bars(args.prices)
    news = read_news(args.news)
    result = run(bars, news, initial=args.capital)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (args.out / "report.md").write_text(report(result, "SYNTHETIC DEMO — not historical prices" if args.demo else f"User-provided CSV: {args.prices.name} (not independently verified)"), encoding="utf-8")
    print((args.out / "report.md").read_text())


if __name__ == "__main__":
    main()
