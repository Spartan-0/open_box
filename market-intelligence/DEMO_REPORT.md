# Open Box Market Intelligence — research report

**Data:** SYNTHETIC DEMO — not historical prices

**Historical simulation only. No live trades, signals, or investment recommendations.**

Training ended 2025-02-14; held-out evaluation 2025-02-17 to 2025-08-11.
Virtual capital: $100.00; target exposure cap: 25%; modeled trading costs are charged per side at 15 bps.
Model directional accuracy on completed held-out labels: 50.4% (262 training examples).

| Strategy | Final virtual value | Return | Max closing drawdown | Rebalances |
|---|---:|---:|---:|---:|
| Logistic Model | $100.47 | 0.47% | 0.58% | 18 |
| Moving Average | $102.01 | 2.01% | 2.71% | 75 |
| Buy And Hold Same Asset | $117.42 | 17.42% | 15.33% | 1 |

The benchmark is buy-and-hold of the same input asset, not a broad-market index. It uses 100% exposure and no circuit breaker; comparisons are not risk-adjusted.
The model is frozen before testing. Its scores are uncalibrated estimates, not guarantees. Signals use prior closing data and modeled fills at the next session open.
Fractional shares, daily bars and cost estimates simplify execution. Taxes, liquidity, spreads beyond estimated costs, intraday drawdown, and price gaps are not fully modeled. A 10% drawdown halt exits at a subsequent open and cannot guarantee a maximum loss.
No inference about real profitability can be made from synthetic data. Test historical data across multiple regimes before evaluating any hypothesis.
