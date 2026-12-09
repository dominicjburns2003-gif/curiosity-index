"""
Curiosity Index - step 41: where does the strategy's edge come from?

As pre-registered in docs/factor_plan.md (committed on 9 Dec 2026 before this
was written):
  1. the live strategy's return above the average member company, regressed
     on the Fama-French 5 factors and momentum;
  2. the same strategy with a controls-only model (momentum, size,
     volatility, no attention), compared with the live (products) model.

Also holds the shared set-up used by model_choice_test.py and
seasonality_test.py: the live strategy as in learning_rate_test.py (top 100
among S&P 500 members at the time, January 2022 onwards). Nothing here
changes the live model or its record.

Writes data/processed/factor_summary.csv and factor_loadings.csv.

Run it from the project folder:
    python src/factor_test.py
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

import walk_forward as wf
from backtest import FACTORS
from broad_tests import MEMBERSHIP_PATH, group_panel
from replication import as_score
from strategy import portfolio

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data" / "processed"

CONTROLS_ONLY = wf.CONTROLS  # momentum, log market cap, volatility
N_TOP = 100


def t_stat(x: pd.Series) -> float:
    x = x.dropna()
    return x.mean() / (x.std() / np.sqrt(len(x)))


def live_setup(panel: pd.DataFrame | None = None) -> tuple[pd.DataFrame, np.ndarray]:
    """All US companies (what the model is trained on), and which rows are
    S&P 500 members at the time (what the strategy may buy)."""
    if panel is None:
        panel = pd.read_csv(DATA_DIR / "panel_monthly.csv")
    panel = panel[panel["cohort"].isin(["original", "expansion", "broad"])].reset_index(drop=True)
    data_panel = group_panel(panel, panel["ticker"].notna())
    added = pd.read_csv(MEMBERSHIP_PATH).set_index("ticker")["sp500_added"]
    joined = data_panel["ticker"].map(added)
    member = (joined.notna() & (joined.str[:7] <= data_panel["month"])).to_numpy()
    return data_panel, member


def walk_forward(data: pd.DataFrame, features: list[str], make_model=None) -> pd.DataFrame:
    """wf.walk_forward() with any model (by default the live tree settings)."""
    make_model = make_model or (lambda year: HistGradientBoostingRegressor(**wf.MODEL_SETTINGS))
    predictions = []
    for year in range(wf.FIRST_TEST_YEAR, int(data["month"].max()[:4]) + 1):
        train = data[(data["month"] <= f"{year - 1}-11") & data["rank_next"].notna()]
        test = data[data["month"].str.startswith(str(year))]
        if test.empty:
            continue
        model = make_model(year) if callable(make_model) else make_model
        model.fit(train[features], train["rank_next"])
        predictions.append(test[["month", "ticker"]].assign(prediction=model.predict(test[features])))
    return pd.concat(predictions)


def evaluate(predictions: pd.DataFrame, data_panel: pd.DataFrame, member: np.ndarray) -> tuple[pd.DataFrame, float]:
    """Monthly returns of the top 100 members on the predictions, and the average IC."""
    members = data_panel[member].reset_index(drop=True)
    score = as_score(predictions, data_panel)[member].reset_index(drop=True)
    result = portfolio(members, score, use_filter=False, hold=1, n_top=N_TOP)
    result["excess"] = result["net"] - result["benchmark"]
    scored = members.assign(score=score).dropna(subset=["score", "ret_next"])
    ic = scored.groupby("month").apply(
        lambda g: g["score"].corr(g["ret_next"], method="spearman"), include_groups=False)
    return result, ic.mean()


def row(name: str, result: pd.DataFrame, ic: float) -> dict:
    return {"model": name, "months": len(result), "first_month": result.index.min(),
            "last_month": result.index.max(), "excess_per_month": result["excess"].mean(),
            "t_stat": t_stat(result["excess"]), "strategy_100": 100 * (1 + result["net"]).prod(),
            "average_100": 100 * (1 + result["benchmark"]).prod(), "ic": ic}


def difference(a: pd.DataFrame, b: pd.DataFrame) -> tuple[float, float]:
    """Monthly difference in net return, a minus b, and its t-statistic."""
    d = (a["net"] - b["net"]).dropna()
    return d.mean(), t_stat(d)


def factors_next() -> pd.DataFrame:
    """Factor returns on the row of month t are those of month t+1, when the picks are held."""
    factors = pd.read_csv(DATA_DIR / "ff_factors_monthly.csv", index_col="month")
    factors.index = (pd.PeriodIndex(factors.index, freq="M") - 1).astype(str)
    return factors


def regress(y: pd.Series, factors: pd.DataFrame) -> pd.DataFrame:
    """OLS of y on a constant and the factors: coefficient and t for each."""
    data = pd.concat([y.rename("y"), factors[FACTORS]], axis=1, join="inner").dropna()
    X = np.column_stack([np.ones(len(data)), data[FACTORS].to_numpy()])
    coef, *_ = np.linalg.lstsq(X, data["y"].to_numpy(), rcond=None)
    resid = data["y"].to_numpy() - X @ coef
    se = np.sqrt(np.diag(resid @ resid / (len(data) - X.shape[1]) * np.linalg.inv(X.T @ X)))
    r2 = 1 - resid @ resid / ((data["y"] - data["y"].mean()) ** 2).sum()
    return pd.DataFrame({"term": ["alpha"] + FACTORS, "coef": coef, "t_stat": coef / se,
                         "months": len(data), "r2": r2})


def main() -> None:
    data_panel, member = live_setup()
    features = wf.VERSIONS["products"]
    data = wf.rank_within_month(data_panel, features)

    live, live_ic = evaluate(walk_forward(data, features), data_panel, member)
    controls, controls_ic = evaluate(walk_forward(data, CONTROLS_ONLY), data_panel, member)

    # 1. Factor regressions
    factors = factors_next()
    loadings = pd.concat([
        regress(live["excess"], factors).assign(series="above the average member"),
        regress(live["net"] - factors["RF"].reindex(live.index), factors).assign(series="above the risk-free rate"),
        regress(controls["excess"], factors).assign(series="controls only, above the average member"),
    ])
    loadings.to_csv(DATA_DIR / "factor_loadings.csv", index=False)

    # 2. Controls only vs the live model
    diff, diff_t = difference(live, controls)
    summary = pd.DataFrame([row("live (products)", live, live_ic), row("controls only", controls, controls_ic)])
    summary["difference_vs_controls"] = [diff, np.nan]
    summary["difference_t"] = [diff_t, np.nan]
    summary.to_csv(DATA_DIR / "factor_summary.csv", index=False)

    pd.set_option("display.width", 200)
    print(summary.round(4).to_string(index=False))
    print(f"\nLive minus controls only: {diff:+.3%} a month (t {diff_t:.2f})\n")
    print(loadings.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
