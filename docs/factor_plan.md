# Where does the strategy's edge come from? (pre-registered)

Written on 9 December 2026, before any of this was coded or run, and
committed so the date can be checked.

## Why

The tree model's own feature importance (`tree_importance.csv`) puts about
half of its splits on the three controls: market cap (19%), momentum (19%)
and volatility (13%). So the strategy's small lead over the average company
could simply be a tilt towards smaller or trending stocks, which the
standard factors already explain, rather than anything about attention.
Two checks answer this.

## What is run

The live strategy exactly as in `learning_rate_test.py` and `l2_test.py`:
top 100 among S&P 500 members at the time, picks from January 2022 to the
latest month with known returns, held 1 month, equal amounts, 0.1% costs,
tree settings unchanged (learning rate 0.05, 200 trees, depth 3, L2 1).
The model is trained on all US companies, as the live model is; the live
model and its record are not changed.

**1. Factor regression.** The strategy's monthly return above the average
member company is regressed on the Fama-French 5 factors and momentum
(`Mkt-RF, SMB, HML, RMW, CMA, Mom`) for the same month, as in
`backtest.py`. Reported: the alpha (what is left over) and its t-statistic,
and each factor's loading with its t-statistic. The same is done for the
strategy's own return above the risk-free rate.

**2. A controls-only model.** The same tree model, same settings and same
rules, but given only the three controls (momentum, log market cap,
volatility) and **no attention at all**. This is the fair "nothing to do
with Wikipedia" baseline: the existing "company" version already includes
company attention. Reported for the controls-only model and the live
(products) model: return above the average member (t), $100 became, the
information coefficient (IC), and the monthly difference between the two
(products minus controls only) with its t-statistic.

## How it will be judged (fixed now)

- **The edge is explained by the factors** if the alpha of the return above
  the average company is smaller than the raw excess and its t-statistic is
  below 1.96.
- **Attention adds something beyond the controls** only if the monthly
  difference (products minus controls only) has a t-statistic of 1.96 or
  more. Otherwise the conclusion is that attention adds nothing that can be
  told apart from size, momentum and volatility.
- Expected beforehand: a positive loading on SMB (equal amounts across 500
  companies tilt towards smaller ones than the S&P 500 index), no
  significant alpha, and no significant difference from the controls-only
  model.
- Run once and reported whatever the result.
