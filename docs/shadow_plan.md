# A shadow record: the live model trained on index members at the time (pre-registered)

Written on 9 December 2026, before any of this was coded or run, and
committed so the date can be checked.

## Why

The live model is trained on every company in today's S&P 500 and
Nasdaq-100 (and the consumer list), going back to 2017. Today's list is
chosen with hindsight: it includes companies that joined the index *because*
their shares soared (Palantir, AppLovin, Carvana) and leaves out companies
that shrank and dropped out. A model trained on it may learn patterns that
partly reflect how the list was chosen. The live picks themselves are made in
real time, so the live record is honest either way; the open question is
which way of training makes better picks **going forward**, and only data
that does not exist yet can answer it.

Backtests cannot settle it, because every backtest of the current model uses
the same hindsight list. A quick check on 9 Dec 2026 (not planned in advance,
and not used for this decision) rebuilt the November and December 2026 picks
with a model trained on members only: $100 became $95.54 against $97.34,
five weeks of data and well within noise.

## What is recorded

**The live strategy is not changed.** Alongside it, from the picks chosen at
the end of **December 2026** (held in **January 2027**), a **shadow** set of
picks is recorded every month, made in exactly the same way except for one
thing:

| | Live (unchanged) | Shadow |
|---|---|---|
| Model and settings | tree, learning rate 0.05, 200 trees, depth 3, L2 1 | the same |
| Retrained | each January, on rows up to the previous November | the same |
| **Trained on** | **all tracked US companies, every month since 2017** | **only company-months in the S&P 500 at the time** (`index_membership.csv`), with next month's return ranked among those members |
| Features | ranked across all tracked companies each month | the same |
| Chosen from | all tracked US companies | the same |
| Picks | top 100, equal amounts, held 1 month | the same |
| Bought | at the close on the first trading day after recording | the same |
| Costs | 0.1% of every amount traded | the same |

The shadow picks are written to `data/processed/shadow_picks_log.csv` as
soon as they can be made, before any of their returns exist, and are never
changed (as `live_picks_log.csv`). `src/shadow_record.py` makes them and
values both records day by day with the same rules as `track_record.py`.
November and December 2026 are not back-filled: their returns were already
partly seen.

## How it will be judged (fixed now)

- **First review in January 2028**, after 12 complete months (January to
  December 2027). Nothing is decided before then, whatever the record shows.
- Reported then: each record's value of $100, its return above the average
  company, and the **monthly difference (shadow minus live)** with its
  t-statistic.
- **The live model switches to member-only training only if the shadow is
  ahead with a t-statistic of 1.96 or more.** Otherwise the live model stays
  as it is and the shadow keeps running.
- **Honest expectation:** the two share most of their picks (60 of 100 in
  the December 2026 rebuild), so the monthly difference will be small and
  noisy; 12 months will very likely not be enough to tell them apart. The
  point is to collect the only evidence that can settle the question.
- The shadow is always labelled as a comparison, never as the strategy.

## Limitations, known now

- `index_membership.csv` lists today's S&P 500 members and the date each
  joined. Companies that left the index before it was built are not in the
  data at all, so the shadow removes only part of the hindsight. Companies
  that join or leave the index after it was built are not updated
  automatically.
- If the update fails on the day the live picks are recorded, the shadow may
  be recorded a day later and bought at a different close; the dates are
  kept in the log.
