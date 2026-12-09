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

## Results (added on 9 Dec 2026, after running `src/factor_test.py` once)

January 2022 to October 2026 picks, 58 months (57 in the regressions: the
factors run to September 2026), top 100 among S&P 500 members at the time,
after costs. The live model's result is slightly different from the 23 Nov
checks (+0.17%, t 1.01) because one more month (October 2026) and the
refreshed data are included.

**2. Controls only vs the live model**

| Model | Above average member, a month (t) | $100 became | IC |
|---|---|---|---|
| Live (attention + controls) | +0.16% (1.10) | $183 | +0.002 |
| Controls only (no attention) | +0.19% (1.14) | $185 | +0.002 |
| Average member company | | $168 | |

Live minus controls only: **−0.03% a month (t −0.31).**

**1. Factor regression of the live strategy's return above the average member**

| | Coefficient | t |
|---|---|---|
| Alpha (a month) | +0.19% | 1.49 |
| Market (Mkt-RF) | 0.05 | 1.84 |
| Size (SMB) | 0.15 | 2.66 |
| Value (HML) | −0.09 | −1.57 |
| Profitability (RMW) | −0.09 | −2.02 |
| Investment (CMA) | 0.07 | 1.15 |
| Momentum (Mom) | 0.01 | 0.39 |

R² 0.34. On its return above the risk-free rate, the strategy has a market
beta of 1.00, size 0.36 (t 4.9), investment 0.34 (t 4.1), and an alpha of
+0.22% a month (t 1.33).

**Verdict, by the rules fixed in advance:**

- **Attention adds nothing beyond the controls.** A model that never sees
  Wikipedia does as well (slightly better) than the live model; the
  difference is −0.03% a month, t −0.31.
- **The edge is not explained away by the factors, but it is not
  significant either.** The alpha (+0.19%, t 1.49) is if anything larger
  than the raw excess (+0.16%), mainly because the tilt towards smaller
  companies cost money: small companies lagged over the period (SMB
  averaged −0.27% a month, so a loading of 0.15 cost about 0.04% a
  month). So the
  rule's first condition (alpha smaller than the raw excess) is not met;
  the second (t below 1.96) is.
- **As expected**, the strategy leans towards smaller companies (SMB 0.15,
  t 2.7) than the average member. **Not expected:** a tilt away from
  profitable companies (RMW −0.09, t −2.0), and no momentum tilt despite
  momentum being one of the model's two most used features.
- **Reading:** the model's small, insignificant edge comes from the
  controls, not from attention. This is consistent with the feature
  importance (half the splits on size, momentum and volatility) and with the
  earlier finding that company attention alone adds nothing.
