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
