# Year-on-year attention, to remove seasonality (pre-registered)

Written on 9 December 2026, before any of this was coded or run, and
committed so the date can be checked.

## Why

Every attention growth feature compares this month with the average of the
previous 6 months. Many products are seasonal: toys and games peak in
December, travel in summer, flu and allergy drugs in their seasons, sports
brands around big events. So a toy maker looks like it has a "surge" in
product attention every December, whatever is happening to the company.
Ranking companies against each other each month does not remove this,
because seasons differ between sectors. Comparing each month with **the
same month a year earlier** removes the regular calendar pattern.

## What is run

**1. How seasonal is the current feature? (descriptive, no test)** The
average correlation, across companies, between `product_growth` in a month
and in the same month a year earlier. A clearly positive number means the
feature repeats with the calendar.

**2. The test.** Three year-on-year features, built in the test script only
(the live panel and model are not changed):

- `product_yoy`: log((product views in month t + 1) / (the same products'
  views in month t-12 + 1)), counting only products with views in both
  months (as `product_growth` counts only products with full history);
- `company_yoy`: the same for the company page;
- `gap_yoy`: `product_yoy` minus `company_yoy`.

The **year-on-year model** replaces `product_growth`, `company_growth` and
`gap` with these three; everything else (company_abn and the three
controls, tree settings, rules) is unchanged. It is compared with the live
(products) model in the setup of `factor_plan.md`: top 100 among S&P 500
members at the time, January 2022 onwards, after costs. The year-on-year
features start in January 2018 (pageviews start in 2017); the model handles
the missing 2017 values as missing.

Reported for both: return above the average member (t), $100 became, IC,
and the monthly difference (year-on-year minus live) with its t-statistic.

## How it will be judged (fixed now)

- **Removing seasonality helps** only if the monthly difference has a
  t-statistic of 1.96 or more. Even then the live model is not changed
  without a separate, pre-registered decision, and the result is counted as
  one more test among the many already run.
- Expected beforehand: product_growth clearly seasonal (correlation above
  0.1), but little change in the strategy's result, because the earlier
  tests found no strong product-attention effect to clean up.
- Run once and reported whatever the result.

## Number of tests

With `factor_plan.md` and `model_choice_plan.md`, written the same day,
this brings the project's pre-registered questions to 21. With so many, a
single t-statistic of about 2 is not strong evidence; a stricter bar such
as t of 3 (Harvey, Liu and Zhu, 2016) is noted alongside the usual 1.96.

## Results (added on 9 Dec 2026, after running `src/seasonality_test.py` once)

**1. How seasonal are the features?** Average correlation, across companies,
with the same month a year earlier:

| Feature | Correlation |
|---|---|
| product_growth (6-month) | +0.18 |
| company_growth (6-month) | +0.11 |
| gap (6-month) | +0.04 |
| product_yoy | −0.24 |
| company_yoy | −0.26 |
| gap_yoy | −0.33 |

As expected, `product_growth` repeats with the calendar (+0.18). The
year-on-year features remove that; their negative correlation is
mechanical (a one-off spike raises this year's figure and lowers next
year's, when it becomes the comparison month), not a new seasonality.

**2. The test.** January 2022 to October 2026 picks, 58 months, top 100 among
S&P 500 members at the time, after costs (average member: $100 became $168):

| Model | Above average member, a month (t) | $100 became | IC |
|---|---|---|---|
| Live (6-month growth) | +0.16% (1.10) | $183 | +0.002 |
| Year-on-year | +0.18% (1.16) | $185 | −0.001 |

Year-on-year minus live: **+0.02% a month (t 0.27).**

**Verdict, by the rule fixed in advance: removing seasonality does not
help.** The product feature is clearly seasonal, but taking the season out
changes the result by 0.02% a month, well within noise. As expected, there
was little product-attention effect to clean up. The live model is not
changed.

**All three checks of 9 Dec 2026 together:** attention adds nothing beyond
size, momentum and volatility; a linear model does about as well as the
trees; choosing the settings properly or removing seasonality changes
nothing. 21 pre-registered questions, none passing t 3.
