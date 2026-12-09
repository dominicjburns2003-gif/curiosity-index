"""
Curiosity Index - step 43: year-on-year attention, to remove seasonality.

As pre-registered in docs/seasonality_plan.md (committed on 9 Dec 2026 before
this was written):
  1. descriptive: how much does product_growth repeat with the calendar
     (average correlation, across companies, with the same month a year earlier)?
  2. test: a model with year-on-year features (product_yoy, company_yoy,
     gap_yoy) in place of product_growth, company_growth and gap, compared with
     the live (products) model in the set-up of factor_test.py.

The year-on-year features are built here only; the live panel and model are
not changed.

Writes data/processed/seasonality_summary.csv.

Run it from the project folder:
    python src/seasonality_test.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

import walk_forward as wf
from factor_test import difference, evaluate, live_setup, row, walk_forward

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data" / "processed"

YOY = ["product_yoy", "company_yoy", "gap_yoy"]
YOY_VERSION = ["company_abn"] + YOY + wf.CONTROLS


def yoy_features() -> pd.DataFrame:
    """Year-on-year growth of product and company views, per company and month."""
    views = pd.read_csv(DATA_DIR / "pageviews_monthly.csv")

    company = views[views["kind"] == "company"].pivot(index="month", columns="ticker", values="views")
    company = company.where(company > 0)
    company_yoy = np.log((company + 1) / (company.shift(12) + 1))

    # Only products with views both this month and the same month a year earlier
    product = views[views["kind"] == "product"].pivot(index="month", columns="article", values="views")
    product = product.reindex(pd.Index(sorted(product.index)))
    both = (product > 0) & (product.shift(12) > 0)
    ticker_of = views[views["kind"] == "product"].groupby("article")["ticker"].first()
    now = product.where(both).T.groupby(ticker_of).sum(min_count=1).T
    year_ago = product.shift(12).where(both).T.groupby(ticker_of).sum(min_count=1).T
    product_yoy = np.log((now + 1) / (year_ago + 1))

    out = pd.concat([product_yoy.stack().rename("product_yoy"),
                     company_yoy.stack().rename("company_yoy")], axis=1)
    out.index.names = ["month", "ticker"]
    out["gap_yoy"] = out["product_yoy"] - out["company_yoy"]
    return out.reset_index()


def seasonal_correlation(panel: pd.DataFrame, column: str) -> float:
    """Average, across companies, of the correlation between a feature and itself 12 months earlier."""
    wide = panel.pivot(index="month", columns="ticker", values=column).sort_index()
    corr = wide.apply(lambda s: s.corr(s.shift(12)) if s.notna().sum() >= 36 else np.nan)
    return corr.mean()


def main() -> None:
    panel = pd.read_csv(DATA_DIR / "panel_monthly.csv").merge(yoy_features(), on=["month", "ticker"], how="left")
    data_panel, member = live_setup(panel)

    # 1. How seasonal are the features? (descriptive)
    us = data_panel
    seasonality = {c: seasonal_correlation(us, c) for c in ["product_growth", "gap", "company_growth"] + YOY}
    print("Average correlation with the same month a year earlier:")
    for c, v in seasonality.items():
        print(f"  {c:15} {v:+.3f}")

    # 2. The test
    data = wf.rank_within_month(data_panel, sorted(set(wf.VERSIONS["products"]) | set(YOY_VERSION)))
    live, live_ic = evaluate(walk_forward(data, wf.VERSIONS["products"]), data_panel, member)
    yoy, yoy_ic = evaluate(walk_forward(data, YOY_VERSION), data_panel, member)

    diff, diff_t = difference(yoy, live)
    summary = pd.DataFrame([row("live (products, 6-month growth)", live, live_ic),
                            row("year-on-year", yoy, yoy_ic)])
    summary["difference_vs_live"] = [np.nan, diff]
    summary["difference_t"] = [np.nan, diff_t]
    for c, v in seasonality.items():
        summary[f"seasonal_corr_{c}"] = v
    summary.to_csv(DATA_DIR / "seasonality_summary.csv", index=False)

    pd.set_option("display.width", 200)
    print()
    print(summary.iloc[:, :11].round(4).to_string(index=False))
    print(f"\nYear-on-year minus live: {diff:+.3%} a month (t {diff_t:.2f})")


if __name__ == "__main__":
    main()
