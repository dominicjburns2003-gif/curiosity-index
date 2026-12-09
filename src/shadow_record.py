"""
Curiosity Index - step 44: the shadow record.

As pre-registered in docs/shadow_plan.md (committed on 9 Dec 2026 before this
was written). The live strategy is not changed. Alongside it, each month, this
records the picks a second model would make: the same tree model, settings,
features and rules as the live one, but trained only on company-months that
were S&P 500 members at the time (index_membership.csv), so that it does not
learn from today's hindsight-chosen list of companies.

  - the shadow picks start with those chosen at the end of December 2026
    (held in January 2027) and are added to shadow_picks_log.csv as soon as
    they can be made, the same day as the live picks, and never changed;
  - both records are then followed day by day with the rules of
    track_record.py: bought at the close on the first trading day after being
    recorded, held to the end of the month, 0.1% costs on every change.

Nothing here is a strategy: the shadow is a comparison, first reviewed in
January 2028 (docs/shadow_plan.md).

Writes to data/processed/:
  shadow_picks_log.csv      the shadow picks (only ever added to)
  shadow_track_daily.csv    value of $100 by day: shadow, live, average company, S&P 500
  shadow_track_monthly.csv  one row per month held

Run it from the project folder:
    python src/shadow_record.py
    python src/shadow_record.py --test   # rehearsal on Nov-Dec 2026 picks, writes nothing
"""

from pathlib import Path
import sys

import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from walk_forward import MODEL_SETTINGS, VERSIONS, rank_within_month

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data" / "processed"
MAPPING_DIR = PROJECT_DIR / "data" / "mapping"

SHADOW_FROM = "2026-12"  # first picks: chosen at the end of December 2026, held in January 2027
TOP_N = 100
COST_PER_TRADE = 0.001
VERSION = "shadow: top 100, trained on S&P 500 members at the time"
FEATURES = VERSIONS["products"]
LOG_COLUMNS = ["recorded_on", "month", "version", "rank", "ticker", "score"]


def tracked_panel() -> tuple[pd.DataFrame, pd.Series]:
    """Every tracked US company, features ranked across all of them (as live),
    and which rows were S&P 500 members at the time."""
    panel = pd.read_csv(DATA_DIR / "panel_monthly.csv")
    mapping = pd.read_csv(MAPPING_DIR / "products_to_companies.csv")
    tracked = set(mapping.loc[mapping["cohort"].isin(["original", "expansion", "broad"]), "ticker"])
    everyone = panel[panel["ticker"].isin(tracked)].reset_index(drop=True)
    data = rank_within_month(everyone, FEATURES)
    added = pd.read_csv(MAPPING_DIR / "index_membership.csv").set_index("ticker")["sp500_added"]
    joined = data["ticker"].map(added)
    member = joined.notna() & (joined.str[:7] <= data["month"])
    # The target, next month's return, ranked among the members only
    data["member_rank_next"] = data["ret_next"].where(member).groupby(data["month"]).rank(pct=True)
    return data, member


def shadow_picks(data: pd.DataFrame, member: pd.Series, month: str) -> pd.DataFrame:
    """The shadow's top 100 for one month. As walk_forward.py: the model for a
    month in year Y is trained on rows up to November of Y-1."""
    year = int(month[:4])
    train = data[member & (data["month"] <= f"{year - 1}-11") & data["member_rank_next"].notna()]
    model = HistGradientBoostingRegressor(**MODEL_SETTINGS).fit(train[FEATURES], train["member_rank_next"])
    now = data[data["month"] == month]
    scored = now[["month", "ticker"]].assign(score=model.predict(now[FEATURES]))
    top = scored.nlargest(TOP_N, "score").reset_index(drop=True)
    return top.assign(rank=top.index + 1, version=VERSION)


def growth(prices: pd.DataFrame, tickers: list[str], start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    """Value of 1 invested in equal amounts at the close on `start`, each day to `end` (as track_record.py)."""
    window = prices.loc[start:end, tickers].dropna(axis=1, subset=[start])
    return (window / window.loc[start]).mean(axis=1)


def follow(log: pd.DataFrame, prices: pd.DataFrame, months: list[str]) -> dict[str, tuple[pd.Series, float]]:
    """Daily growth path of each month's picks (one record per month: the first),
    after costs, keyed by the month chosen."""
    days, out, previous = prices.index, {}, set()
    for month in months:
        picks = log[log["month"] == month]
        if picks.empty:
            continue
        picks = picks[picks["recorded_on"] == picks["recorded_on"].min()]
        held = pd.Period(month, freq="M") + 1
        after = days[days > pd.Timestamp(picks["recorded_on"].iloc[0])]
        if after.empty:
            continue
        start, end = after[0], days[days <= held.end_time].max()
        if end <= start:
            continue
        tickers = list(picks["ticker"])
        turnover = len(set(tickers) - previous) / len(tickers) * (2 if previous else 1)
        out[month] = (growth(prices, tickers, start, end), COST_PER_TRADE * turnover)
        previous = set(tickers)
    return out


def track(shadow_log: pd.DataFrame, live_log: pd.DataFrame, prices: pd.DataFrame,
          everyone: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """$100 in the shadow and the live picks, over the months the shadow exists,
    with the average company and the S&P 500 over the shadow's own dates."""
    months = sorted(shadow_log["month"].unique())
    shadow, live = follow(shadow_log, prices, months), follow(live_log, prices, months)
    value = {"shadow": 100.0, "live": 100.0, "average_company": 100.0, "spy": 100.0}
    daily, monthly = [], []
    for month, (path, cost) in shadow.items():
        start, end = path.index[0], path.index[-1]
        paths = {"shadow": path * (1 - cost),
                 "average_company": growth(prices, everyone, start, end),
                 "spy": growth(prices, ["SPY"], start, end)}
        # The live picks over the shadow's dates (normally the same: both are
        # recorded by the same daily update)
        live_path, live_cost = live.get(month, (pd.Series(1.0, index=path.index), 0.0))
        paths["live"] = (live_path * (1 - live_cost)).reindex(path.index).ffill().fillna(1.0)
        if not daily:
            daily.append({"date": start, **value})
        for day in path.index[1:]:
            daily.append({"date": day, **{k: value[k] * paths[k][day] for k in paths}})
        monthly.append({"month_held": str(pd.Period(month, freq="M") + 1), "chosen_at_end_of": month,
                        "through": end.date(), "overlap_with_live": len(
                            set(shadow_log.loc[shadow_log["month"] == month, "ticker"])
                            & set(live_log.loc[live_log["month"] == month, "ticker"])),
                        **{k: paths[k].iloc[-1] - 1 for k in paths}})
        value = {k: value[k] * paths[k].iloc[-1] for k in paths}
    columns = ["date", "shadow", "live", "average_company", "spy"]
    return (pd.DataFrame(daily, columns=columns),
            pd.DataFrame(monthly, columns=["month_held", "chosen_at_end_of", "through", "overlap_with_live",
                                           "shadow", "live", "average_company", "spy"]))


def main() -> None:
    test = "--test" in sys.argv[1:]
    data, member = tracked_panel()
    log_path = DATA_DIR / "shadow_picks_log.csv"
    live_log = pd.read_csv(DATA_DIR / "live_picks_log.csv")
    live_log = live_log[live_log["version"].str.contains("all companies")]

    if test:
        # Rehearsal: the picks the shadow would have made for November and
        # December 2026, "recorded" on the live dates. Nothing is written.
        months = sorted(m for m in live_log["month"].unique() if m <= data["month"].max())
        log = pd.concat([shadow_picks(data, member, m).assign(
            recorded_on=live_log.loc[live_log["month"] == m, "recorded_on"].min())
            for m in months])[LOG_COLUMNS]
    else:
        log = pd.read_csv(log_path) if log_path.exists() else pd.DataFrame(columns=LOG_COLUMNS)
        latest = data["month"].max()
        if latest >= SHADOW_FROM and latest not in set(log["month"]):
            today = pd.Timestamp.today().strftime("%Y-%m-%d")
            new = shadow_picks(data, member, latest).assign(recorded_on=today)
            log = pd.concat([log, new[LOG_COLUMNS]])
            log.to_csv(log_path, index=False)
            print(f"Shadow record: added the picks for {latest}")
        elif not log_path.exists():
            log.to_csv(log_path, index=False)  # the column names, so the app can read the file

    prices = pd.read_csv(DATA_DIR / "prices_daily.csv", index_col="date", parse_dates=True)
    everyone = sorted(data["ticker"].unique())
    daily, monthly = track(log, live_log, prices, everyone)
    if test:
        print(monthly.to_string(index=False))
        print(daily.tail(1).to_string(index=False))
        return
    daily.to_csv(DATA_DIR / "shadow_track_daily.csv", index=False)
    monthly.to_csv(DATA_DIR / "shadow_track_monthly.csv", index=False)
    if monthly.empty:
        print(f"Shadow record: no picks held yet (the first are chosen at the end of {SHADOW_FROM})")
    for row in monthly.itertuples():
        print(f"{row.month_held}: shadow {row.shadow:+.2%}, live {row.live:+.2%}, "
              f"average company {row.average_company:+.2%}, S&P 500 {row.spy:+.2%}")


if __name__ == "__main__":
    main()
