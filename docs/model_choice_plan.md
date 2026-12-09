# Do the trees help, and can the settings be chosen without the test years? (pre-registered)

Written on 9 December 2026, before any of this was coded or run, and
committed so the date can be checked.

## Why

Two questions a machine-learning examiner will ask:

1. **Would a straight-line model do as well?** Gradient-boosted trees can
   find interactions and thresholds, but with a weak signal they may add
   nothing over a linear model on the same features. If so, that is a
   finding in itself.
2. **How should the learning rate be chosen?** The learning-rate and L2
   checks (`learning_rate_plan.md`, `l2_plan.md`) showed the conclusion does
   not depend on the setting, but they judged every setting on the test
   years, which is fine for robustness but is not a way of choosing one.
   The principled way is to choose inside each training window, using only
   the past ("nested" validation).

## What is run

The live strategy as in `factor_plan.md` (top 100 among S&P 500 members at
the time, January 2022 onwards, 1 month, equal amounts, 0.1% costs, trained
on all US companies, retrained each January), with the products features
ranked within each month as before. Three models:

1. **Tree, fixed settings** (as now: learning rate 0.05, depth 3).
2. **Ridge regression** (a linear model with a small penalty, alpha = 1,
   fixed now) on the same ranked features, predicting the same target.
3. **Tree, settings chosen by nested validation.** Each January, the
   training data (rows up to November of the previous year) is split in
   time: the last 12 months of rows are the validation set, and the model
   is fitted on rows up to two months before it (one month's gap, so no
   training target overlaps a validation month). Every combination of
   learning rate {0.01, 0.025, 0.05, 0.1, 0.2} and depth {2, 3, 4} (15 in
   all, 200 trees, other settings unchanged) is scored by its average
   monthly Spearman IC on the validation set. The best one is refitted on
   the whole training window and predicts the coming year. The settings
   chosen each year are reported.

Reported for each: return above the average member (t), $100 became, IC;
and the monthly difference between each model and the fixed-settings tree,
with its t-statistic.

## How it will be judged (fixed now)

- **Trees beat a linear model** only if the fixed tree minus ridge monthly
  difference has a t-statistic of 1.96 or more; otherwise the trees add
  nothing measurable over a linear model.
- **Nested validation** is the answer to "how should the settings be
  chosen". It is reported alongside the fixed settings, not instead of
  them, and the live model is not changed by it. If the chosen settings
  swing from year to year, that is further evidence the setting does not
  matter for a signal this weak.
- Expected beforehand: ridge and both trees within about 0.1% a month of
  each other, none significant.
- Run once and reported whatever the result.

## Results (added on 9 Dec 2026, after running `src/model_choice_test.py` once)

**Coding detail settled before any result was seen:** ridge regression
cannot take missing values, which the trees treat as a branch of their own.
The first run stopped with an error before producing any output. A missing
rank is therefore set to 0.5 (the middle) and each feature gets a 0/1 column
saying it was missing, so the linear model has the same information.

January 2022 to October 2026 picks, 58 months, top 100 among S&P 500 members
at the time, after costs (average member: $100 became $168):

| Model | Above average member, a month (t) | $100 became | IC | vs fixed tree, a month (t) |
|---|---|---|---|---|
| **Tree, fixed settings (live)** | **+0.16% (1.10)** | **$183** | **+0.002** | |
| Ridge (linear) | +0.07% (0.36) | $172 | −0.001 | −0.09% (−0.63) |
| Tree, nested validation | +0.14% (0.91) | $180 | +0.007 | −0.02% (−0.27) |

Settings chosen by nested validation (validation IC in brackets):

| Test year | Learning rate | Depth |
|---|---|---|
| 2022 | 0.025 | 4 (+0.054) |
| 2023 | 0.2 | 4 (+0.025) |
| 2024 | 0.01 | 3 (+0.026) |
| 2025 | 0.01 | 4 (+0.048) |
| 2026 | 0.025 | 3 (+0.021) |

**Verdict, by the rules fixed in advance:**

- **The trees do not beat a linear model measurably**: the fixed tree is
  ahead of ridge by 0.09% a month, but with t 0.63. Neither is significant.
- **Nested validation gives almost the same result as the fixed settings**
  (−0.02% a month, t −0.27). The choice jumps around: learning rates from
  0.01 to 0.2 across five years, which confirms that the setting does not
  matter for a signal this weak. The live model keeps 0.05, as planned.
- **Not expected:** the validation ICs (+0.02 to +0.05) are several times
  higher than the ICs the same models then reach on the test years (about
  +0.007). Picking the best of 15 settings flatters the validation score,
  and what worked in one year did not carry into the next. This is itself
  the strongest argument against tuning on any period and reporting that
  period's result.
