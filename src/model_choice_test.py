"""
Curiosity Index - step 42: do the trees help, and can the settings be chosen
without the test years?

As pre-registered in docs/model_choice_plan.md (committed on 9 Dec 2026
before this was written), in the set-up of factor_test.py:
  1. the tree model with its fixed settings (the live model's);
  2. ridge regression (a linear model, alpha = 1) on the same features;
  3. the tree with its learning rate and depth chosen each January by nested
     validation: the last 12 months of the training window are held out, the
     15 candidate settings are fitted on the rows before them (with a one-month
     gap) and scored by the average monthly Spearman IC; the best one is
     refitted on the whole window.

Writes data/processed/model_choice_summary.csv and model_choice_settings.csv.

Run it from the project folder:
    python src/model_choice_test.py
"""

from itertools import product
from pathlib import Path

import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import MissingIndicator, SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline, make_union

import walk_forward as wf
from factor_test import difference, evaluate, live_setup, row, walk_forward

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data" / "processed"

GRID = list(product([0.01, 0.025, 0.05, 0.1, 0.2], [2, 3, 4]))  # (learning rate, depth)


def month_shift(month: str, n: int) -> str:
    return str(pd.Period(month, freq="M") + n)


def mean_ic(frame: pd.DataFrame, prediction) -> float:
    scored = frame.assign(p=prediction)
    return scored.groupby("month").apply(
        lambda g: g["p"].corr(g["rank_next"], method="spearman"), include_groups=False).mean()


def nested_choice(data: pd.DataFrame, features: list[str], year: int) -> tuple[float, int, float]:
    """The (learning rate, depth) with the best validation IC, using training rows only."""
    last = f"{year - 1}-11"                       # last training row (its target is December)
    first_valid = month_shift(last, -11)          # the last 12 months of rows are the validation set
    inner_last = month_shift(first_valid, -2)     # one-month gap: no inner target falls in validation
    known = data[data["rank_next"].notna()]
    inner = known[known["month"] <= inner_last]
    valid = known[(known["month"] >= first_valid) & (known["month"] <= last)]
    scores = {}
    for rate, depth in GRID:
        settings = {**wf.MODEL_SETTINGS, "learning_rate": rate, "max_depth": depth}
        model = HistGradientBoostingRegressor(**settings).fit(inner[features], inner["rank_next"])
        scores[(rate, depth)] = mean_ic(valid, model.predict(valid[features]))
    (rate, depth), best = max(scores.items(), key=lambda kv: kv[1])
    return rate, depth, best


def main() -> None:
    data_panel, member = live_setup()
    features = wf.VERSIONS["products"]
    data = wf.rank_within_month(data_panel, features)

    fixed, fixed_ic = evaluate(walk_forward(data, features), data_panel, member)
    # Ridge cannot take missing values (the trees treat them as a branch of their
    # own): a missing rank is set to 0.5, the middle, and a 0/1 column per feature
    # says it was missing, so the linear model gets the same information
    linear = make_pipeline(
        make_union(SimpleImputer(strategy="constant", fill_value=0.5),
                   MissingIndicator(features="all")),
        Ridge(alpha=1.0))
    ridge, ridge_ic = evaluate(walk_forward(data, features, linear), data_panel, member)

    chosen = []

    def nested_model(year: int) -> HistGradientBoostingRegressor:
        rate, depth, ic = nested_choice(data, features, year)
        chosen.append({"test_year": year, "learning_rate": rate, "max_depth": depth, "validation_ic": ic})
        print(f"{year}: chose learning rate {rate}, depth {depth} (validation IC {ic:+.4f})", flush=True)
        return HistGradientBoostingRegressor(**{**wf.MODEL_SETTINGS, "learning_rate": rate, "max_depth": depth})

    nested, nested_ic = evaluate(walk_forward(data, features, nested_model), data_panel, member)

    summary = pd.DataFrame([row("tree, fixed settings (live)", fixed, fixed_ic),
                            row("ridge (linear)", ridge, ridge_ic),
                            row("tree, nested validation", nested, nested_ic)])
    diffs = [(float("nan"), float("nan")), difference(ridge, fixed), difference(nested, fixed)]
    summary["difference_vs_fixed_tree"] = [d for d, _ in diffs]
    summary["difference_t"] = [t for _, t in diffs]
    summary.to_csv(DATA_DIR / "model_choice_summary.csv", index=False)
    pd.DataFrame(chosen).to_csv(DATA_DIR / "model_choice_settings.csv", index=False)

    pd.set_option("display.width", 200)
    print()
    print(summary.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
