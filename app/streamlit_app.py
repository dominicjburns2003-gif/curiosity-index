"""
Curiosity Index - the web app (pre-pitch version).

Three tabs, all read from the files the pipeline writes to data/processed/:
  Explorer        - one company: attention, click-through and share price
  Results         - the portfolio sorts and the out-of-sample model, honestly
  Method & data   - how it works, sources and limits

The monthly signal board, trending products and the full backtest page come later.

Run it from the project folder:
    streamlit run app/streamlit_app.py
"""

import math
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data" / "processed"
GITHUB_URL = "https://github.com/dominicjburns2003-gif/curiosity-index"

# Fixed colour order: the company page first, then its products (at most 4)
COLOURS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"]
CLICK_COLOUR = "#52514e"  # click-through and price each get their own colour,
PRICE_COLOUR = "#6250d6"  # so they are never confused with a page
GRID = "rgba(128,128,128,0.2)"
# Hover boxes: small and see-through, so they cover as little of the chart as possible
HOVER_LABEL = dict(bgcolor="rgba(255,255,255,0.82)", bordercolor="#dbe3ee",
                   font=dict(size=11, family="Inter, sans-serif", color="#0f1b2d"))
DISCLAIMER = "Student research project. Not investment advice."
# Wikipedia titles must start with a capital letter, so restore the real names
TITLE_FIXES = {"IPhone": "iPhone", "IPad": "iPad", "IMac": "iMac", "IPod": "iPod"}


def pretty(article: str) -> str:
    """A Wikipedia title as people write the name."""
    first, _, rest = article.replace("_", " ").partition(" ")
    return " ".join(filter(None, [TITLE_FIXES.get(first, first), rest]))

SIGNAL_LABELS = {
    "company_abn": "Unusual company attention",
    "company_growth": "Rising company attention",
    "product_growth": "Rising product attention",
    "gap": "Products ahead of company",
    "conversion_vs_normal": "Unusual click-through",
    "conversion_change": "Rising click-through",
}
SIGNAL_MEANINGS = {
    "company_abn": "The company's page is much busier than usual",
    "company_growth": "Views of the company's page are rising",
    "product_growth": "Views of its product pages are rising",
    "gap": "Its products are getting more attention than the company",
    "conversion_vs_normal": "More product readers than usual click through to the company",
    "conversion_change": "Click-through is up on the month before",
}
VERSION_LABELS = {
    "company": "Company attention only",
    "products": "+ product attention",
    "clicks": "+ product attention and click-through",
}
STRATEGY_COLOUR = "#e8590c"  # orange: the strategy stands out from the grey and navy benchmarks
VERSION_COLOURS = {"company": "#9aa5b1", "products": "#2a78d6", "clicks": "#eb6834"}


def verdict(t: float) -> tuple[str, str]:
    """Plain-English verdict from a t-statistic, and its style class."""
    if t >= 2:
        return "Likely real", "yes"
    if t >= 1.5:
        return "Promising, not proven", "promising"
    if t >= 0.5:
        return "Positive but weak", "weak"
    return "No effect", "no"


def chip(t: float) -> str:
    label, style = verdict(t)
    return f'<span class="ci-chip {style}">{label}</span>'


def html_table(headers: list[str], rows: list[list[str]], numeric: set[int]) -> str:
    """A simple styled table; columns in `numeric` are right-aligned."""
    head = "".join(f'<th class="{"num" if i in numeric else ""}">{h}</th>' for i, h in enumerate(headers))
    body = "".join("<tr>" + "".join(f'<td class="{"num" if i in numeric else ""}">{c}</td>'
                                    for i, c in enumerate(row)) + "</tr>" for row in rows)
    return f'<div class="ci-table-wrap"><table class="ci-table"><tr>{head}</tr>{body}</table></div>'

st.set_page_config(page_title="Curiosity Index", page_icon=":material/query_stats:", layout="wide")

# Charts: no zoom or pan, so touching a chart on a phone shows the values
# instead of zooming in; and no floating toolbar
CHART_CONFIG = {"displayModeBar": False, "scrollZoom": False}

# Page styling: Streamlit's defaults plus a hero banner, white cards on a light
# grey page, and a footer. Kept in one place so the look is easy to change.
PAGE_CSS = """
<style>
/* Page: a light blue-grey background, so the navy banner, tab bar and footer
   frame white cards, and the whole page shares one colour scheme */
.stApp { background: #eef2f7; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stMainBlockContainer"] { max-width: 1180px; padding-top: 3.4rem; padding-bottom: 1rem; }

/* Banner */
.ci-hero { background: linear-gradient(135deg, #0f1b2d 0%, #16325a 60%, #1f4f8f 100%);
           color: #fff; border-radius: 16px; padding: 40px 44px 30px; margin-bottom: 18px; }
.ci-eyebrow { font-size: .76rem; letter-spacing: .12em; text-transform: uppercase;
              color: #9ec5f4; font-weight: 600; margin-bottom: 14px; }
.ci-hero h1 { color: #fff; font-size: 2.7rem; font-weight: 700; margin: 0 0 12px;
              line-height: 1.1; padding: 0; letter-spacing: -.02em; }
.ci-lead { font-size: 1.1rem; color: #d7e3f4; max-width: none; margin: 0 0 26px; line-height: 1.6; }
.ci-lead b { color: #fff; font-weight: 600; }
.ci-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px 28px;
            border-top: 1px solid rgba(255,255,255,.16); padding-top: 20px; }
.ci-stat .n { display: block; font-size: 1.4rem; font-weight: 600; color: #fff; }
.ci-stat .l { font-size: .82rem; color: #9fb3cc; }
.ci-updated { margin-top: 14px; font-size: .78rem; color: #8ea4bf; }

/* Tab bar: a navy strip matching the banner */
[data-testid="stTabs"] [role="tablist"] { background: #16325a; border-radius: 12px; padding: 6px; gap: 4px; }
[data-testid="stTabs"] [role="tablist"]::after { display: none; }
[data-testid="stTab"] { border-radius: 8px; padding: 8px 18px; border: none !important;
                        box-shadow: none !important; height: auto; }
[data-testid="stTab"] p { color: #c9d6e8; font-size: .95rem; font-weight: 600; }
[data-testid="stTab"][aria-selected="true"] { background: rgba(255,255,255,.14); }
[data-testid="stTab"][aria-selected="true"] p { color: #fff; }
[data-testid="stTab"]:hover p { color: #fff; }

/* Content cards: white, with a blue accent line along the top */
[class*="st-key-card"] { background: #fff; border-radius: 12px; padding: 22px 24px 14px;
                         border: 1px solid #dbe3ee; border-top: 3px solid #2a78d6;
                         box-shadow: 0 1px 3px rgba(15,27,45,.05); }
[class*="st-key-card"] h2, [class*="st-key-card"] h3 { color: #16325a; }

/* Results summary: one row per question, with a plain verdict label */
.ci-answer { display: flex; justify-content: space-between; align-items: center; gap: 18px;
             padding: 14px 0; border-bottom: 1px solid #e6ebf2; }
.ci-answer:last-child { border-bottom: none; }
.ci-q { font-weight: 600; color: #0f1b2d; }
.ci-d { font-size: .9rem; color: #4a5568; margin-top: 3px; line-height: 1.45; }
.ci-chip { white-space: nowrap; font-size: .8rem; font-weight: 600; padding: 5px 12px; border-radius: 999px; }
.ci-chip.no { background: #eef1f5; color: #4a5568; }
.ci-chip.maybe { background: #fdf1dc; color: #8a5a00; }
.ci-chip.weak { background: #e6eef8; color: #1f4f8f; }
.ci-chip.promising { background: #cfe3fb; color: #0b4a91; box-shadow: inset 0 0 0 1px #8fbcee; }
.ci-chip.strongest { background: #e8f6ec; color: #22744a; box-shadow: inset 0 0 0 1px #a9dbbb; }
.ci-picks { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 6px 18px;
            margin: 8px 0 12px; font-size: .9rem; }
.ci-picks span { color: #6b7280; font-size: .82rem; }
.ci-chip.yes { background: #e3f3e8; color: #1d6b3a; }
.ci-table a { color: #1c5cab; text-decoration: none; font-weight: 500; }
.ci-table a:hover { text-decoration: underline; }

/* Results tables */
.ci-table-wrap { overflow-x: auto; margin: 6px 0 14px; }
.ci-table { width: 100%; border-collapse: collapse; font-size: .9rem; }
.ci-table th { text-align: left; color: #4a5568; font-weight: 600; font-size: .76rem;
               text-transform: uppercase; letter-spacing: .05em; padding: 10px 12px;
               border-bottom: 2px solid #e6ebf2; white-space: nowrap; }
.ci-table td { padding: 12px; border-bottom: 1px solid #eef1f5; vertical-align: middle; color: #0f1b2d; }
.ci-table tr:last-child td { border-bottom: none; }
.ci-table .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.ci-table .sub { display: block; color: #6b7280; font-size: .83rem; margin-top: 2px; }
.st-key-card_overview .ci-table td:first-child { min-width: 230px; }
.st-key-card_overview .ci-table .num .sub { font-size: .76rem; }

/* Company picker: a highlighted panel so visitors notice it straight away */
.st-key-picker { background: #16325a; border-radius: 12px; padding: 18px 22px 20px; }
.ci-picker-title { color: #fff; font-size: 1.2rem; font-weight: 700; margin-bottom: 2px; }
.ci-picker-hint { color: #c9d6e8; font-size: .9rem; margin-bottom: 10px; }
.st-key-company_picker [role="group"] { background: #fff; border: 2px solid #9ec5f4; border-radius: 10px;
    min-height: 54px; box-shadow: 0 2px 10px rgba(0,0,0,.18); }
.st-key-company_picker [role="group"]:hover, .st-key-company_picker [role="group"]:focus-within {
    border-color: #fff; }
.st-key-company_picker input[role="combobox"] { font-size: 1.1rem; font-weight: 600; color: #0f1b2d;
    height: 50px; }
.st-key-company_picker button svg { width: 26px; height: 26px; color: #2a78d6; }

/* Key-number cards: a light navy tint */
[data-testid="stMetric"] { background: #e6eef8; border-color: #cfdcec !important; }
[data-testid="stMetricLabel"] p { color: #16325a; font-weight: 600; }
[data-testid="stMetricValue"] { color: #0f1b2d; }
.st-key-vix_green [data-testid="stMetric"] { background: #e3f3e8; border-color: #a9dbbb !important; }
.st-key-vix_green [data-testid="stMetricValue"] { color: #1d6b3a; }
.st-key-vix_amber [data-testid="stMetric"] { background: #fdf1dc; border-color: #f0c987 !important; }
.st-key-vix_amber [data-testid="stMetricValue"] { color: #8a5a00; }
.st-key-vix_red [data-testid="stMetric"] { background: #fde7e7; border-color: #f2b1b1 !important; }
.st-key-vix_red [data-testid="stMetricValue"] { color: #b42318; }
.st-key-metrics_row [data-testid="stMetricValue"] { font-size: 1.75rem; }
.st-key-metrics_row [data-testid="stColumn"] > div { height: 100%; }
.ci-about { margin: 0 0 6px; color: #d6e2f3; font-size: .95rem; line-height: 1.5; }
.st-key-picker [data-testid="stElementContainer"]:has(.ci-about) { margin-top: -0.25rem; }
.ci-about b { color: #fff; }
.ci-about a { color: #9ec5f4; text-decoration: none; }
.st-key-metrics_row [data-testid="stMetricValue"] *, .st-key-metrics_row [data-testid="stMetricLabel"] * {
    white-space: normal; overflow: visible; text-overflow: clip; }

/* Drop-down sections */
[data-testid="stExpander"] details { background: #fff; border-color: #dbe3ee; }

/* Footer: a navy strip that closes the page */
.ci-footer { margin-top: 36px; padding: 22px 26px; border-radius: 12px; background: #0f1b2d;
             color: #9fb3cc; font-size: .85rem; display: flex; justify-content: space-between;
             flex-wrap: wrap; gap: 8px 24px; }
.ci-footer a { color: #9ec5f4; text-decoration: none; }

@media (max-width: 720px) {
  .ci-hero { padding: 26px 22px 20px; }
  .ci-hero h1 { font-size: 2rem; }
  .ci-lead { font-size: 1rem; }
  .ci-stats { display: grid; grid-template-columns: 1fr 1fr; gap: 16px 20px; }
  .ci-stat .n { font-size: 1.2rem; }
  .ci-answer { flex-direction: column; align-items: flex-start; gap: 8px; }
  [class*="st-key-card"] h3 { font-size: 1.3rem; }
  [class*="st-key-card"] { padding: 16px 14px 8px; }
  [data-testid="stTab"] { padding: 8px 10px; }
  /* Key numbers in a 2 x 2 grid on phones instead of one long column */
  .st-key-metrics_row [data-testid="stHorizontalBlock"] { flex-wrap: wrap; gap: 10px; }
  .st-key-metrics_row [data-testid="stColumn"] { flex: 1 1 calc(50% - 10px) !important;
                                                 min-width: calc(50% - 10px) !important; }
  .st-key-metrics_row [data-testid="stMetricValue"] { font-size: 1.25rem; }
}
</style>
"""


DATA_FILES = {
    "universe": PROJECT_DIR / "data" / "mapping" / "products_to_companies.csv",
    "views": DATA_DIR / "pageviews_monthly.csv",
    "daily": DATA_DIR / "pageviews_recent.csv",
    "prices": DATA_DIR / "prices_daily.csv",
    "conversion": DATA_DIR / "conversion_monthly.csv",
    "sorts": DATA_DIR / "sorts_summary.csv",
    "model": DATA_DIR / "walk_forward_summary.csv",
    "model_monthly": DATA_DIR / "walk_forward_monthly.csv",
    "strategy": DATA_DIR / "strategy_summary.csv",
    "strategy_monthly": DATA_DIR / "strategy_monthly.csv",
    "live_picks": DATA_DIR / "live_picks_log.csv",
    "earnings": DATA_DIR / "earnings_test_summary.csv",
    "longer": DATA_DIR / "longer_test_summary.csv",
    "track_daily": DATA_DIR / "track_record_daily.csv",
    "track_monthly": DATA_DIR / "track_record_monthly.csv",
    "clickthrough": DATA_DIR / "clickthrough_tests_summary.csv",
    "trending": DATA_DIR / "trending.csv",
    "discovery": DATA_DIR / "discovery.csv",
    "currencies": PROJECT_DIR / "data" / "mapping" / "quote_currencies.csv",
    "descriptions": PROJECT_DIR / "data" / "mapping" / "company_descriptions.csv",
    "replication": DATA_DIR / "replication_summary.csv",
    "replication_monthly": DATA_DIR / "replication_monthly.csv",
    "broad": DATA_DIR / "broad_summary.csv",
    "broad_monthly": DATA_DIR / "broad_monthly.csv",
    "broad_clicks": DATA_DIR / "broad_clickthrough.csv",
    "overview": DATA_DIR / "strategy_overview.csv",
    "ftse": DATA_DIR / "ftse_summary.csv",
    "risk_signals": DATA_DIR / "risk_signals_summary_extended.csv",
    "crypto": DATA_DIR / "crypto_summary.csv",
    "crypto_strategy": DATA_DIR / "crypto_strategy_summary.csv",
    "worry_weekly": DATA_DIR / "worry_gauge_weekly.csv",
    "worry_latest": DATA_DIR / "worry_gauge_latest.csv",
    "attention_weekly": DATA_DIR / "market_attention_weekly.csv",
    "attention_log": DATA_DIR / "market_attention_live_log.csv",
    "attention_track": DATA_DIR / "market_attention_live_track.csv",
    "ftse_monthly": DATA_DIR / "ftse_monthly.csv",
    "last_update": DATA_DIR / "last_update.json",
}
CLICKTHROUGH_PLAN_URL = GITHUB_URL + "/blob/main/docs/clickthrough_tests_plan.md"
EARNINGS_PLAN_URL = GITHUB_URL + "/blob/main/docs/earnings_test_plan.md"
REPLICATION_PLAN_URL = GITHUB_URL + "/blob/main/docs/expansion_replication_plan.md"
BROAD_PLAN_URL = GITHUB_URL + "/blob/main/docs/broad_universe_plan.md"
FTSE_PLAN_URL = GITHUB_URL + "/blob/main/docs/ftse_plan.md"
PLAN_URL = GITHUB_URL + "/blob/main/docs/strategy_plan.md"
LIVE_TEST_PLAN_URL = GITHUB_URL + "/blob/main/docs/live_market_attention_plan.md"
DEV_END = "2024-12"  # last month of the development period (see src/strategy.py)


@st.cache_data
def load_data(versions: tuple) -> dict:
    """Read the data files once and keep them in memory. The argument is the
    files' last-changed times: when the daily update (or a push) changes a
    file, it changes, so the cache is refreshed instead of serving old data."""
    data = {}
    for name, path in DATA_FILES.items():
        if not path.exists() and name in ("ftse", "ftse_monthly", "risk_signals", "crypto", "crypto_strategy", "worry_weekly", "worry_latest", "attention_weekly", "attention_log", "attention_track"):
            data[name] = pd.DataFrame()  # before the UK tests have first run
        elif name == "daily":
            data[name] = pd.read_csv(path, usecols=["date"])["date"].max()
        elif name == "descriptions":
            data[name] = (pd.read_csv(path, keep_default_na=False).set_index("ticker")["description"]
                          if path.exists() else pd.Series(dtype=str))
        elif name == "currencies":
            data[name] = (pd.read_csv(path).set_index("ticker")["currency"] if path.exists()
                          else pd.Series(dtype=str))
        elif name == "last_update":
            data[name] = pd.read_json(path, typ="series")
        elif name == "prices":
            data[name] = pd.read_csv(path, index_col="date", parse_dates=True)
        else:
            data[name] = pd.read_csv(path)
    return data


@st.cache_data(ttl=900, show_spinner=False)
def latest_prices(tickers: tuple) -> pd.DataFrame:
    """Latest price and its date for each ticker from Yahoo (about 15 minutes
    delayed during trading), kept for 15 minutes. For display only: every test
    uses daily closing prices. Empty if Yahoo does not answer."""
    try:
        bars = yf.download(list(tickers), period="5d", interval="1d", progress=False,
                           auto_adjust=True, threads=True)["Close"].ffill()
    except Exception:
        return pd.DataFrame(columns=["price", "date"])
    last = bars.iloc[-1].dropna()
    return pd.DataFrame({"price": last, "date": bars.index[-1].normalize()})


def price_status(day: pd.Timestamp) -> str:
    """'live' wording during US trading hours, otherwise the close it refers to."""
    now = pd.Timestamp.now(tz="America/New_York")
    trading = now.weekday() < 5 and (9, 30) <= (now.hour, now.minute) < (16, 0)
    if trading and day.date() == now.date():
        return f"live, about {now - pd.Timedelta(minutes=15):%-H:%M} New York time (15-minute delay)"
    return f"at the close on {day:%-d %b %Y}"


data = load_data(tuple(path.stat().st_mtime if path.exists() else 0 for path in DATA_FILES.values()))
universe, views, prices = data["universe"], data["views"], data["prices"]
last_day = pd.Timestamp(data["daily"])
# When the daily update last ran (it runs every evening, even when there is no new
# data, e.g. at weekends); the newest data itself lags by a day or two
checked = pd.Timestamp(data["last_update"]["checked_at_utc"])
# The evening update runs after the US market close, so its data is the latest there
# will be until the next evening: it is current for the following day. (Before
# 20:00 UTC, e.g. a run started by hand, it is current for that same day.)
current_for = checked.normalize() + pd.Timedelta(days=1 if checked.hour >= 20 else 0)
checked_local = checked.tz_localize("UTC").tz_convert("Europe/Paris")
price_day = prices.index.max()

# ---- Header -------------------------------------------------------------------
st.html(PAGE_CSS)
st.html(f"""
<div class="ci-hero">
  <div class="ci-eyebrow">Research project &middot; emlyon business school</div>
  <h1>Curiosity Index</h1>
  <p class="ci-lead">Does public curiosity about a company's products tell us anything about its
     stock? The index follows English Wikipedia at three levels: views of a <b>company's own
     page</b>, views of its <b>products' pages</b>, and the share of product readers who
     <b>click through</b> to the company. It then tests whether these predict the following
     month's returns.</p>
  <div class="ci-stats">
    <div class="ci-stat"><span class="n">{universe.loc[universe['cohort'] != 'crypto', 'ticker'].nunique()}</span><span class="l">US and UK listed stocks, plus {universe.loc[universe['cohort'] == 'crypto', 'ticker'].nunique()} crypto</span></div>
    <div class="ci-stat"><span class="n">{(universe['product_article'].fillna('') != '').sum()}</span><span class="l">product pages</span></div>
    <div class="ci-stat"><span class="n">{last_day.year - int(views['month'].min()[:4])} years</span><span class="l">of daily Wikipedia views</span></div>
    <div class="ci-stat"><span class="n">{current_for:%a %-d %b}</span><span class="l">latest edition</span></div>
  </div>
  <div class="ci-updated">Updated every evening after the US close (last: {checked_local:%-d %b, %H:%M} Paris time) · prices to {price_day:%-d %b} · Wikipedia views to {last_day:%-d %b}</div>
</div>
""")

explorer, trending_tab, mood_tab, discovery_tab, results, track, method = st.tabs(
    ["Explorer", "Trending", "Market mood", "Discovery", "Results", "Track record", "Method and data"])

# ---- Explorer -------------------------------------------------------------------
with explorer:
    companies = universe.drop_duplicates("ticker").sort_values("company")
    labels = {r.ticker: f"{r.company} ({r.ticker})" for r in companies.itertuples()}
    default = list(labels).index("NVO") if "NVO" in labels else 0
    with st.container(key="picker"):
        st.markdown('<div class="ci-picker-title">Choose a company to explore</div>'
                    f'<div class="ci-picker-hint">{len(labels)} companies and cryptocurrencies. Click the box below, or start '
                    'typing a name or ticker to search.</div>', unsafe_allow_html=True)
        ticker = st.selectbox("Company", list(labels), index=default, format_func=labels.get,
                              label_visibility="collapsed", key="company_picker")
        row = companies.set_index("ticker").loc[ticker]
        about = data["descriptions"].get(ticker, "")
        market = ("Cryptocurrency, priced in dollars" if ticker.endswith("-USD")
                  else "London Stock Exchange" if ticker.endswith(".L") else "US-listed")
        st.markdown(
            f'<div class="ci-about"><b>{row["company"]}</b> · {about[:1].upper() + about[1:] if about else ""}'
            f'{" · " if about else ""}{row["sector"]} · {market} · '
            f'<a href="https://en.wikipedia.org/wiki/{row["company_article"]}" target="_blank">Wikipedia page</a></div>',
            unsafe_allow_html=True)

    pages = views[views["ticker"] == ticker].copy()
    pages["month"] = pd.to_datetime(pages["month"])
    clicks = data["conversion"][data["conversion"]["ticker"] == ticker].copy()
    clicks["month"] = pd.to_datetime(clicks["month"])
    price = (prices[ticker].loc[str(pages["month"].min().year):].dropna() if ticker in prices
             else pd.Series(dtype=float))
    live = latest_prices((ticker,))
    if ticker in live.index and (price.empty or live.at[ticker, "date"] >= price.index[-1]):
        price.loc[live.at[ticker, "date"]] = live.at[ticker, "price"]  # today's latest price
    price_note = price_status(price.index[-1]) if len(price) else "not available"
    # London shares are mostly quoted in pence: show them in pounds
    currency = data["currencies"].get(ticker, "USD")
    if currency == "GBp":
        price = price / 100
    symbol = {"GBp": "£", "GBP": "£", "EUR": "€"}.get(currency, "$")

    # Key numbers for the latest complete month, each against its own recent past
    company_series = pages[pages["kind"] == "company"].groupby("month")["views"].sum(min_count=1).dropna()
    product_series = pages[pages["kind"] == "product"].groupby("month")["views"].sum(min_count=1).dropna()
    latest = company_series.index.max()

    def vs_normal(series: pd.Series) -> str:
        normal = series.iloc[-7:-1].mean()  # the 6 months before
        return f"{series.iloc[-1] / normal - 1:+.0%} vs normal"

    # Four boxes, always the same shape: a value and a line underneath. Where a number
    # does not exist for this company, the box says so in grey instead of being shorter
    uk = ticker.endswith(".L")
    crypto = ticker.endswith("-USD")
    missing = dict(delta_color="off", delta_arrow="off", border=True, height="stretch")
    shown = dict(border=True, height="stretch")
    c1, c2, c3, c4 = st.container(key="metrics_row").columns(4)
    c1.metric("Wikipedia page" if crypto else "Company page", f"{company_series.iloc[-1]:,.0f} views",
              vs_normal(company_series), **shown)
    if len(product_series):
        c2.metric("Product pages", f"{product_series.iloc[-1]:,.0f} views", vs_normal(product_series), **shown)
    elif crypto:
        c2.metric("Product pages", "—", "not applicable", **missing,
                  help="A cryptocurrency has no products of its own; it is followed by its own page.")
    else:
        c2.metric("Product pages", "—", "no product pages tracked", **missing,
                  help="No product page on Wikipedia passed the checks for this company (most banks, "
                       "utilities and industrial firms have none), so it is followed by its company "
                       "page alone.")
    if len(clicks) >= 2:
        change = (clicks["conversion"].iloc[-1] - clicks["conversion"].iloc[-2]) * 100
        c3.metric("Click-through rate", f"{clicks['conversion'].iloc[-1]:.2%}", f"{change:+.2f} pts", **shown)
    elif crypto:
        c3.metric("Click-through rate", "—", "not applicable", **missing,
                  help="Click-through measures readers moving from product pages to a company's page.")
    elif uk:
        c3.metric("Click-through rate", "—", "not collected for UK companies", **missing,
                  help="Click-through needs Wikipedia's whole monthly click history (about 50 GB) "
                       "downloaded again for each new company; it was not collected for the FTSE 100, "
                       "as it did not help predict returns in the US.")
    else:
        c3.metric("Click-through rate", "—", "no product pages" if not len(product_series) else "not available",
                  **missing, help="The share of a company's product-page readers who click through to "
                                  "the company's page; it needs at least one product page.")
    year_ago = price.loc[: price.index[-1] - pd.DateOffset(years=1)] if len(price) else price
    price_label = (f"{'Price' if crypto else 'Share price'}, "
                   f"{'live' if price_note.startswith('live') else 'last close'}")
    if len(price):
        c4.metric(price_label, f"{symbol}{price.iloc[-1]:,.2f}",
                  f"{price.iloc[-1] / year_ago.iloc[-1] - 1:+.0%} in a year" if len(year_ago)
                  else "less than a year of prices", **(shown if len(year_ago) else missing))
    else:
        c4.metric(price_label, "—", "no price data", **missing)
    # Wikipedia's overall traffic moves too (it fell through 2026), so give the
    # typical company's change as a benchmark for the numbers above
    all_companies = views[views["kind"] == "company"].pivot_table(
        index="month", columns="ticker", values="views", aggfunc="sum")
    typical = (all_companies.iloc[-1] / all_companies.iloc[-7:-1].mean() - 1).median()
    normal_from, normal_to = (latest - pd.DateOffset(months=6)), (latest - pd.DateOffset(months=1))
    click_note = (f"Click-through: {clicks['month'].iloc[-1]:%B %Y}, change in percentage points from "
                  f"{clicks['month'].iloc[-2]:%B %Y}. " if len(clicks) >= 2 else "")
    st.caption(f"**Time frames.** Page views: {latest:%B %Y}, against their average over the 6 months "
               f"before ({normal_from:%B} to {normal_to:%B %Y}), shown as \"vs normal\". {click_note}"
               f"Share price: {price_note}; change over the 12 months to that date. For comparison, the "
               f"typical company page was {typical:+.0%} vs normal in {latest:%B}, as Wikipedia's overall "
               f"traffic changes too.")

    chart_card = st.container(key="card_chart")
    # Three stacked charts sharing ONE date axis, so the hover line and tooltip
    # cover all of them at the same date (not two y-axes on one chart, which
    # would let the scales suggest a link)
    fig = go.Figure()
    order = list(pages.loc[pages["kind"] == "company", "article"].unique()) + \
        sorted(pages.loc[pages["kind"] == "product", "article"].unique())
    for colour, article in zip(COLOURS, order):
        series = pages[pages["article"] == article]
        kind = series["kind"].iloc[0]
        name = "Company page" if kind == "company" else pretty(article)
        fig.add_trace(go.Scatter(
            x=series["month"], y=series["views"], name=name, mode="lines",
            line=dict(color=colour, width=3 if kind == "company" else 2),
            hovertemplate="%{y:.3s} views<extra>" + name + "</extra>",
        ))
    fig.add_trace(go.Scatter(
        x=clicks["month"], y=clicks["conversion"] * 100, name="Click-through", mode="lines",
        line=dict(color=CLICK_COLOUR, width=2), yaxis="y2",
        hovertemplate="%{y:.2f}%<extra>Click-through</extra>",
    ))
    fig.add_trace(go.Scatter(
        x=price.index, y=price, name="Share price", mode="lines",
        line=dict(color=PRICE_COLOUR, width=1.5), yaxis="y3",
        hovertemplate=symbol + "%{y:,.2f}<extra>Share price</extra>",
    ))
    fig.update_layout(
        yaxis=dict(title="Views a month (log)", type="log", dtick=1, gridcolor=GRID, domain=[0.52, 1]),
        yaxis2=dict(title="Click-through (%)", gridcolor=GRID, domain=[0.27, 0.46], rangemode="tozero"),
        yaxis3=dict(title=f"Share price ({symbol})", gridcolor=GRID, domain=[0, 0.21]),
        xaxis=dict(showgrid=False, anchor="y3", hoverformat="%b %Y",
                   showspikes=True, spikemode="across", spikesnap="cursor",
                   spikedash="dot", spikethickness=1, spikecolor="#888"),
        hovermode="x unified", hoversubplots="axis", height=720,
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0),
        margin=dict(l=10, r=10, t=40, b=10), plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", font=dict(family="Inter, sans-serif"), dragmode=False, hoverlabel=HOVER_LABEL,
    )
    fig.update_xaxes(fixedrange=True)
    fig.update_yaxes(fixedrange=True)
    with chart_card:
        st.markdown(f"**{labels[ticker]}**: attention, click-through and share price")
        st.plotly_chart(fig, width="stretch", config=CHART_CONFIG)

    with st.expander("How to read this chart"):
        st.markdown(
            "- **Top:** monthly views on English Wikipedia by human readers, on a log scale so the "
            "company and its products (which can differ 100-fold) fit on one chart. Renamed pages "
            "have all their titles added up, and one-day spikes that look automated are capped.\n"
            "- **Middle:** of everyone who read the company's product pages that month, the share "
            "who clicked a link to the company's own page. Months with 10 clicks or fewer are "
            "hidden by Wikipedia, so they count as zero here.\n"
            "- **Bottom:** daily share price, adjusted for splits and dividends.\n"
            "- Hover (or tap, on a phone) anywhere to see all three at the same date. Seeing them move together does "
            "**not** show that one causes the other: that is what the **Results** tab tests."
        )

# ---- Trending ---------------------------------------------------------------------
with trending_tab:
    trend = data["trending"]

    shown = pd.concat([trend.head(12), trend.tail(6)])
    live = latest_prices(tuple(sorted(shown["ticker"].unique())))

    def latest_session(ticker: str) -> str:
        """Change on the latest trading day: live price (or last close) vs the close before."""
        if ticker not in live.index:
            return "n/a"
        day = live.at[ticker, "date"]
        before = prices.loc[prices.index < day, ticker].dropna()
        return f"{live.at[ticker, 'price'] / before.iloc[-1] - 1:+.1%}" if len(before) else "n/a"

    def trend_rows(df: pd.DataFrame) -> list[list[str]]:
        return [[f'{pretty(r.product)}<span class="sub">{r.company} ({r.ticker})</span>',
                 f"{r.views_week:,.0f}", f"{r.change:+.0%}", f"{r.company_change:+.0%}",
                 f"{r.price_change:+.1%}", latest_session(r.ticker)] for r in df.itertuples()]

    headers = ["Product", "Views, latest week", "vs usual week", "Company page vs usual week",
               "Share price, latest week", "Share price, latest day"]
    week_start, week_end = pd.Timestamp(trend["week_start"].iloc[0]), pd.Timestamp(trend["week_end"].iloc[0])
    usual_start, usual_end = week_start - pd.Timedelta(days=56), week_start - pd.Timedelta(days=1)
    price_from, price_to = pd.Timestamp(trend["price_from"].iloc[0]), pd.Timestamp(trend["price_to"].iloc[0])
    latest_day_label = (price_status(live["date"].max()) if len(live) else "not available right now")
    time_frames = (
        f"**Time frames.** Latest week: {week_start:%-d %b} to {week_end:%-d %b %Y} (the 7 most recent "
        f"days of Wikipedia data). Usual week: the average week over the 8 weeks before, "
        f"{usual_start:%-d %b} to {usual_end:%-d %b}. The company page column uses the same two "
        f"periods. Share price, latest week: close on {price_from:%-d %b} to close on {price_to:%-d %b}. "
        f"Share price, latest day: {latest_day_label}, against the previous close."
    )
    spy_week = (trend["price_change"] - trend["price_vs_market"]).iloc[0]
    week = f"{pd.Timestamp(trend['week_start'].iloc[0]):%-d %b} to {pd.Timestamp(trend['week_end'].iloc[0]):%-d %b %Y}"
    with st.container(key="card_trending"):
        st.subheader("Trending products this week")
        st.markdown(
            f"Product pages getting much more attention than usual: views from {week}, against the "
            f"average week over the 8 weeks before. The company page column shows whether interest "
            f"in the company itself is rising too, and the share price columns how its shares moved "
            f"over the same week and on the latest trading day."
        )
        st.markdown(time_frames)
        st.html(html_table(headers, trend_rows(trend.head(12)), numeric={1, 2, 3, 4, 5}))
        st.caption(f"The S&P 500 moved {spy_week:+.1%} over the latest week. Only the {len(trend)} product "
                   f"pages with at least 2,000 views in a usual week are included. Seasonal events show up "
                   f"too (for example sweets around Halloween).")

    with st.container(key="card_cooling"):
        st.subheader("Cooling off")
        st.html(html_table(headers, trend_rows(trend.tail(6).iloc[::-1]), numeric={1, 2, 3, 4, 5}))

    with st.container(key="card_trend_read"):
        st.subheader("How to read this")
        st.markdown(
            "- **A starting point for research, not a buy list.** A product taking off is a reason "
            "to look at the company, not proof that its shares will rise.\n"
            "- **Product rising, company flat** (for example WhatsApp while Meta's page is quiet) "
            "usually means consumer interest in the product. **Company rising more than its "
            "products** more often means news about the company itself, good or bad.\n"
            "- **Treat huge spikes with care.** In this project's tests, companies whose own page "
            "views tripled in a week went on to do *worse* than the average company: very large "
            "surges are often bad news, or hype that fades.\n"
            "- Updated every evening, after the US market close. Not investment advice."
        )

# ---- Market mood --------------------------------------------------------------------
with mood_tab:
    # Worry gauge: what the public is worried about this week (descriptive, no trading rule)
    worry_weekly, worry_latest = data["worry_weekly"], data["worry_latest"]
    if len(worry_weekly) and len(worry_latest):
        with st.container(key="card_worry"):
            st.subheader("Worry gauge")
            worry_weekly["week_ending"] = pd.to_datetime(worry_weekly["week_ending"])
            now = worry_weekly.iloc[-1]
            week_to = pd.Timestamp(worry_latest["week_ending"].iloc[0])
            st.markdown(
                f"Views of five Wikipedia pages about economic worries (*Recession*, *Stock market crash*, "
                f"*Inflation*, *Stagflation*, *Bank run*) in the 7 days to {week_to:%-d %b %Y}, against "
                f"their average week over the past year. In this project's tests, high worry was followed "
                f"by a **bumpier market**, but did not predict its **direction**, and added little to the "
                f"VIX. The same measure can be built for markets and topics that have no fear index of their own."
            )
            g1, g2, g3 = st.columns(3)
            g1.metric("Worry vs usual week", f"{now['worry_vs_usual']:.2f}x", border=True)
            g2.metric("Past weeks with less worry", f"{now['percentile']:.0%}",
                      help="Share of all weeks since January 2018 with a lower reading.", border=True)
            vix_now = now["vix"]
            vix_level, vix_colour = (("n/a", "none") if pd.isna(vix_now) else ("Calm", "green") if vix_now < 15
                                     else ("Normal", "green") if vix_now < 20 else ("Nervous", "amber")
                                     if vix_now < 30 else ("Stressed", "red"))
            with g3.container(key=f"vix_{vix_colour}"):
                st.metric("VIX (fear index)", f"{vix_now:.1f} · {vix_level}" if pd.notna(vix_now) else "n/a",
                          border=True, help="The S&P 500's expected volatility over the next 30 days, "
                                            "implied by options prices, as an annual %.")
            if pd.notna(vix_now):
                st.markdown(
                    f"**How to read the VIX.** It is the size of S&P 500 moves that options traders expect "
                    f"over the next 30 days, as a yearly %. :green[**Below 20: calm to normal.**] "
                    f":orange[**20 to 30: nervous.**] :red[**Above 30: stressed**] (it reached 82 in March "
                    f"2020). Divided by about 3.5, it gives a typical one-month move: the latest "
                    f"{vix_now:.1f} means about ±{vix_now / 12 ** 0.5:.1f}% over the next month, up or "
                    f"down. It measures expected turbulence, not direction."
                )
            worry_chart = go.Figure(go.Scatter(
                x=worry_weekly["week_ending"], y=worry_weekly["worry_vs_usual"], mode="lines",
                line=dict(color=STRATEGY_COLOUR, width=1.8), name="Worry",
                hovertemplate="%{y:.2f}x the usual week<extra>Week to %{x|%-d %b %Y}</extra>"))
            worry_chart.add_hline(y=1, line_color="#888", line_width=1, line_dash="dot")
            for day, label in [("2020-03-20", "Covid crash"), ("2022-07-29", "2022 recession debate"),
                               ("2025-04-11", "April 2025 tariffs")]:
                row = worry_weekly[worry_weekly["week_ending"] == pd.Timestamp(day)]
                if len(row):
                    worry_chart.add_annotation(x=row["week_ending"].iloc[0], y=math.log10(row["worry_vs_usual"].iloc[0]),
                                               text=label, showarrow=False, yshift=12, font=dict(size=11))
            worry_chart.update_layout(
                yaxis=dict(title="Worry vs usual week (log scale)", type="log", gridcolor=GRID),
                xaxis=dict(showgrid=False), height=300, showlegend=False,
                margin=dict(l=10, r=10, t=20, b=10), plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)", font=dict(family="Inter, sans-serif"), dragmode=False,
                hoverlabel=HOVER_LABEL)
            worry_chart.update_xaxes(fixedrange=True)
            worry_chart.update_yaxes(fixedrange=True)
            st.plotly_chart(worry_chart, use_container_width=True, config={"displayModeBar": False})
            st.markdown(
                "**How to read this chart.** Each point is one week's worry views against the average week "
                "of the year before it. The dotted line at 1 is a usual week: 2 means twice as many views "
                "as usual, 0.5 half as many. The scale is logarithmic, so doubling and halving look the "
                "same size. Spikes mark moments of public alarm, such as the Covid crash, the 2022 "
                "recession debate and the April 2025 tariffs, and tend to come with a bumpier market in "
                "the weeks after. They do not say which way prices will move, and they fade quickly as "
                "the news becomes the new normal."
            )
            st.markdown("**Page by page, this week**")
            st.html(html_table(["Page", "Views, latest week", "vs usual week"],
                               [[r.page, f"{r.views_week:,.0f}", f"{r.vs_usual - 1:+.0%}"]
                                for r in worry_latest.sort_values("vs_usual", ascending=False).itertuples()],
                               numeric={1, 2}))
            st.caption("A description of what the public is reading about, not a trading signal. "
                       "Updated every evening.")

# ---- Discovery ---------------------------------------------------------------------
with discovery_tab:
    found = data["discovery"]
    with st.container(key="card_discovery"):
        st.subheader("Listed companies among Wikipedia's most-read pages")
        start, end = pd.Timestamp(found["week_start"].iloc[0]), pd.Timestamp(found["week_end"].iloc[0])
        st.markdown(
            f"Every day English Wikipedia publishes its 1,000 most-read pages. Of those from "
            f"**{start:%-d %b} to {end:%-d %b %Y}**, these are a company listed in New York or London, "
            f"or a product, brand or service of one, **including companies this index does not "
            f"track**. **Surge** compares the page's busiest day with its average over the rest of "
            f"the week."
        )
        show = st.segmented_control("Show", ["All", "New to the index"], default="All",
                                    key="discovery_filter", label_visibility="collapsed") or "All"
        rows = found if show == "All" else found[found["status"] == "new to the index"]
        status_chip = {"new to the index": '<span class="ci-chip yes">New to the index</span>',
                       "company tracked": '<span class="ci-chip weak">Company tracked</span>',
                       "page tracked": '<span class="ci-chip no">Already tracked</span>'}
        st.html(html_table(
            ["Page", "Company", "Busiest day", "Views that day", "Surge", ""],
            [[f'<a href="https://en.wikipedia.org/wiki/{r.article}" target="_blank">{pretty(r.article)}</a>'
              f'<span class="sub">{r.link}</span>',
              f'{r.company}<span class="sub">{r.ticker} · {r.exchange}</span>',
              f"{pd.Timestamp(r.peak_day):%a %-d %b}", f"{r.peak_views:,.0f}", f"{r.surge:.1f}×",
              status_chip.get(r.status, "")] for r in rows.itertuples()],
            numeric={3, 4},
        ) if len(rows) else "<p>None this week.</p>")
        st.caption(
            "The link between a page and a company comes automatically from Wikidata (Wikipedia's "
            "database of facts) and can be wrong or out of date, for example a product sold years ago: "
            "check before relying on it. Only pages popular enough to reach the daily top 1,000 can "
            "appear (roughly 9,000 views a day or more), so this finds big stories, not quiet ones. "
            "A day a page was not in the top 1,000 is counted at the 1,000th page's views, so a surge "
            "can be larger than shown. Updated every evening. Not investment advice."
        )
    with st.container(key="card_discovery_read"):
        st.subheader("How to read this")
        st.markdown(
            "- **A list of what the public is suddenly curious about**, and which listed companies "
            "are behind it. It is a starting point, not a signal to buy or sell: the tests on the "
            "Results tab found that attention does not reliably predict returns.\n"
            "- **New to the index** companies are candidates to add to the tracked list, where their "
            "attention can be followed over time.\n"
            "- **Very large surges deserve caution:** in the tests, companies whose page views tripled "
            "in a week went on to do worse than average."
        )

# ---- Results ----------------------------------------------------------------------
with results:
    model = data["model"].set_index("version")
    sorts = data["sorts"].set_index("signal").loc[list(SIGNAL_LABELS)]
    strategy = data["strategy"]
    chosen = strategy.loc[strategy["chosen"], "version"].iloc[0]
    chosen_name = strategy.loc[strategy["chosen"], "name"].iloc[0]
    monthly = data["strategy_monthly"]
    run = monthly[monthly["version"] == chosen].sort_values("month").copy()
    run["excess"] = run["net"] - run["average_company"]
    excess_t = run["excess"].mean() / (run["excess"].std() / len(run) ** 0.5)
    first, last = pd.Period(run["month"].iloc[0]), pd.Period(run["month"].iloc[-1])

    # Users see one universe (every S&P 500 and Nasdaq-100 company); how the
    # results were built up is in the research detail sections lower down
    broad, broad_monthly = data["broad"], data["broad_monthly"]

    def broad_row(group: str, test: str, detail: str) -> pd.Series:
        return broad[(broad["group"] == group) & (broad["test"] == test) & (broad["detail"] == detail)].iloc[0]

    # The US results (the UK has its own section below)
    us = universe[universe["cohort"].isin(["original", "expansion", "broad"])]
    group_size = us["ticker"].nunique()
    with_products = us.loc[us["product_article"].fillna("") != "", "ticker"].nunique()
    replication_monthly = data["replication_monthly"]
    group_runs = {
        "Original 68": run.assign(benchmark=run["average_company"]),
        "All 112 companies": replication_monthly[(replication_monthly["group"] == "all 112")
                                                 & (replication_monthly["detail"] == "trained on this group")],
        "44 new companies": replication_monthly[(replication_monthly["group"] == "new 44")
                                                & (replication_monthly["detail"] == "trained on this group")],
    }
    size_runs = {
        "Original 68": monthly[monthly["version"] == "A_size"],
        "All 112 companies": replication_monthly[(replication_monthly["group"] == "all 112")
                                                 & (replication_monthly["detail"] == "by size")],
        "44 new companies": replication_monthly[(replication_monthly["group"] == "new 44")
                                                & (replication_monthly["detail"] == "by size")],
    }
    # The strategy as run live: the top 100. Shown counted fairly, using only companies
    # that were in the S&P 500 at the time (today's members include firms that joined
    # because their shares soared, which a backtest could "pick" with hindsight)
    def broad_run(detail: str) -> pd.DataFrame:
        return broad_monthly[(broad_monthly["group"] == "all")
                             & (broad_monthly["detail"] == detail)].sort_values("month").copy()

    shown_run = broad_run("members at the time: top 100")
    hindsight = broad_row("all", "strategy", "top 100")
    shown_run["excess"] = shown_run["net"] - shown_run["benchmark"]
    shown_t = shown_run["excess"].mean() / (shown_run["excess"].std() / len(shown_run) ** 0.5)

    def answer(question: str, detail: str, t: float, improves: bool = True,
               label: str = "", style: str = "") -> str:
        if not label:
            label, style = verdict(t) if improves else ("No improvement", "no")
        return (f'<div class="ci-answer"><div><div class="ci-q">{question}</div>'
                f'<div class="ci-d">{detail}</div></div><span class="ci-chip {style}">{label}</span></div>')

    earnings = data["earnings"]
    beat_sort = earnings[(earnings["test"] == "sort") & (earnings["signal"] == "product_surge")
                         & (earnings["outcome"] == "beat")].iloc[0]
    reaction_sort = earnings[(earnings["test"] == "sort") & (earnings["signal"] == "product_surge")
                             & (earnings["outcome"] == "reaction")].iloc[0]
    dev = strategy[strategy["period"] == "development"].set_index("version")
    best_improved = dev.loc[["B", "C", "D"], "excess"].max()

    def growth_of_100(returns: pd.Series) -> float:
        return 100 * (1 + returns).prod()

    by_size = broad_run("members at the time: top 100 by size")
    vs_spy = by_size["net"] - by_size["spy"]
    vs_spy_t = vs_spy.mean() / (vs_spy.std() / len(vs_spy) ** 0.5)
    replication = data["replication"]

    def replicated(group: str, test: str, detail: str) -> pd.Series:
        return replication[(replication["group"] == group) & (replication["test"] == test)
                           & (replication["detail"] == detail)].iloc[0]

    new_strategy = replicated("new 44", "strategy", "trained on this group")
    # The long-short research comparison on all companies (company / + products)
    long_short = (broad[(broad["group"] == "all") & (broad["test"] == "long-short")]
                  .set_index("detail").rename(columns={"result": "long_short"})[["long_short", "t_stat"]])
    first_clicks = (replication[(replication["group"] == "all 112") & (replication["test"] == "long-short")]
                    .set_index("detail")["result"])
    product_strategy = broad_row("broad new, with products", "strategy", "equal amounts")
    broad_clicks = data["broad_clicks"]
    clicks_added = broad_clicks[broad_clicks["test"] == "click-through added (long-only)"].iloc[0]
    click_sort = broad_clicks[(broad_clicks["group"] == "broad new")
                              & (broad_clicks["detail"] == "Click-through change")].iloc[0]
    new_products = broad_row("broad new", "long-short", "products")
    new_company = broad_row("broad new", "long-short", "company")
    new_beat = replicated("new 44", "earnings", "beat: top minus bottom third")
    earlier_beat = replicated("all 112", "earnings", "beat: top minus bottom third")
    all_beat = broad_row("all", "earnings", "beat: top minus bottom third")
    # Market timing: does a burst of attention across all companies warn of a weaker market?
    market_answer = ""
    risk = data["risk_signals"]
    if len(risk):
        def risk_row(signal: str, outcome: str, period: str = "Jul 2016-2026") -> pd.Series:
            model = "market-wide + VIX + trend" if signal == "market_wide" else "worry + VIX + trend"
            return risk[(risk["outcome"] == outcome) & (risk["period"] == period) & (risk["model"] == model)
                        & (risk["signal"] == signal)].iloc[0]
        mw = risk_row("market_wide", "ret_next4")
        halves = [risk_row("market_wide", "ret_next4", p)["coefficient"] for p in ("2018-2021", "2022-2026")]
        worry_vol = risk_row("worry", "logvol_next4")
        market_answer = answer(
            "Does a burst of attention across all companies warn of a weaker market?",
            f"It looks like it, and it is the strongest signal for the stock market. When the typical company's "
            f"Wikipedia page is unusually busy, the S&P 500 has tended to do worse over the next 4 weeks "
            f"({mw['coefficient'] * 100:+.2f}% after a typical-sized rise in attention, t = {mw['t_stat']:.2f}, "
            f"2016 to 2026), even after allowing for the market's own fear gauge (the VIX) and its trend, "
            f"and {'in every sub-period' if all(h < 0 for h in halves) else 'not in every sub-period'}. "
            f"That is statistically significant at the standard 5% level (a result this strong would come "
            f"from luck alone less than 1 time in 20). Two reasons to keep watching it rather than treat it as "
            f"settled: it became significant once the data was extended back to 2016, and many tests have "
            f"been run in this project, so one significant result is expected by chance. Views of pages such as *Recession* "
            f"or *Stock market crash* predict a bumpier market, but add little to the VIX "
            f"(t = {worry_vol['t_stat']:.1f}). Switching from shares to bonds on these signals did not "
            f"beat simply holding the S&P 500.".replace("*", ""),
            abs(mw["t_stat"]), label="Strongest stock-market signal", style="strongest")

    # Crypto: does attention to a coin's page predict its price?
    crypto_answer = ""
    crypto = data["crypto"]
    if len(crypto):
        def coin_row(group: str) -> pd.Series:
            return crypto[(crypto["outcome"] == "next_4w") & (crypto["group"] == group)].iloc[0]
        pooled, early, late = (coin_row("pooled"), coin_row("pooled 2017-2021 (exploratory)"),
                               coin_row("pooled 2022-2026 (exploratory)"))
        coins = crypto[(crypto["outcome"] == "next_4w") & crypto["group"].str.endswith("-USD")]
        same_sign = int(((coins["attention_b"] > 0) == (pooled["attention_b"] > 0)).sum())
        crypto_money = ""
        plan = data["crypto_strategy"]
        if len(plan):
            whole = plan[plan["period"] == "whole"].set_index("strategy")
            att, hold, trend = (whole.loc["Attention strategy"], whole.loc["Holding the coins"],
                                whole.loc["Price-trend strategy (check)"])
            crypto_money = (
                f" As a strategy (hold a coin for 4 weeks after its page gets busier than usual, cash "
                f"otherwise), $100 from {pd.Timestamp(att['first_week']):%B %Y} became "
                f"${att['growth_100']:,.0f}, against ${hold['growth_100']:,.0f} for simply holding the coins, "
                f"but with a far smoother ride (worst fall {att['worst_fall']:.0%} against "
                f"{hold['worst_fall']:.0%}; Sharpe ratio {att['sharpe']:.2f} against {hold['sharpe']:.2f}). "
                f"A simple price-trend rule did about as well (Sharpe {trend['sharpe']:.2f}), so attention "
                f"adds little beyond following the price.")
        crypto_answer = answer(
            "Does attention predict crypto prices?",
            f"Yes, in the test as planned, but only in the boom years. When a coin's Wikipedia page "
            f"(Bitcoin, Ethereum, Solana, Cardano) was busier than usual, its price tended to rise over the "
            f"next 4 weeks: {pooled['attention_b'] * 100:+.1f}% after a typical-sized rise in attention "
            f"(t = {pooled['attention_t']:.1f}, {same_sign} of the 4 coins the same way), even allowing for "
            f"its recent price move. That passes the rule set before the test. But almost all of it comes "
            f"from the speculative booms of 2017 and 2020–21 ({early['attention_b'] * 100:+.1f}%, "
            f"t = {early['attention_t']:.1f}); since 2022 it is close to zero "
            f"({late['attention_b'] * 100:+.1f}%, t = {late['attention_t']:.1f}). It looks like a feature "
            f"of hype cycles, not a lasting rule.{crypto_money}",
            pooled["attention_t"], label="Passed, in crypto booms", style="strongest")

    with st.container(key="card_summary"):
        st.subheader("The short answer so far")
        st.html(
            answer("Does buying the companies with the most product curiosity beat the average company?",
                   f"Buying the model's top 100 each month (no short selling, after trading costs) "
                   f"{'beat' if shown_run['excess'].mean() > 0 else 'trailed'} the average company in the "
                   f"S&P 500 by {abs(shown_run['excess'].mean()) * 100:.2f}% a month from "
                   f"{first + 1:%B %Y} to {last + 1:%B %Y}"
                   + (", not enough to rule out luck." if shown_t < 2 else ".")
                   + f" This counts only companies that were in the index at the time. Using today's "
                   f"members instead it looked far better ({hindsight['result'] * 100:+.2f}% a month), but "
                   f"that was hindsight: it picked companies that later soared into the index. What edge "
                   f"there is comes from attention to companies' own pages, not their products.",
                   shown_t)
            + answer("Does attention to products add anything to attention to the company?",
                     f"In the research test (buying the top third and selling the bottom third), a model "
                     f"using product attention did {long_short.loc['products', 'long_short'] * 100:+.2f}% a "
                     f"month over all companies, against {long_short.loc['company', 'long_short'] * 100:+.2f}% "
                     f"for company attention alone. But the gain comes from the first companies studied: in "
                     f"the companies added in November 2026, products added "
                     + ("nothing" if new_products["result"] <= new_company["result"] else "almost nothing")
                     + f" ({new_products['result'] * 100:+.2f}% against {new_company['result'] * 100:+.2f}%).",
                     # The verdict recorded in docs/broad_universe_plan.md: does not replicate
                     0, label="Not confirmed", style="maybe")
            + answer("Does click-through from products to the company add anything?",
                     f"Not to the strategy. Tested on all {with_products} companies with product pages, "
                     f"adding click-through to the model changed the picks' return by "
                     f"{clicks_added['result'] * 100:+.2f}% a month (t = {clicks_added['t_stat']:.1f}). "
                     f"Rising click-through went with slightly higher returns in the first companies "
                     f"studied and in the {with_products - 112} with product pages added on 9 November "
                     f"({click_sort['result'] * 100:+.2f}% a month), though not in the 44 added the day "
                     f"before: too weak and uneven to rely on. It does not predict volatility either.",
                     clicks_added["t_stat"], improves=clicks_added["result"] > 0)
            + answer("Does it beat the S&P 500?",
                     f"Weighted by company size, as most funds are, the picks turned $100 into "
                     f"${growth_of_100(by_size['net']):.0f}, against ${growth_of_100(by_size['spy']):.0f} "
                     f"for the S&P 500. Simply holding all the index companies the same way made "
                     f"${growth_of_100(by_size['benchmark']):.0f}, so "
                     + ("most of the lead comes from the companies tracked, not the signal."
                        if growth_of_100(by_size['benchmark']) > growth_of_100(by_size['spy'])
                        and growth_of_100(by_size['net']) > growth_of_100(by_size['spy'])
                        else "the picks add nothing over the companies they are chosen from."),
                     vs_spy_t)
            + market_answer
            + crypto_answer
            + answer("Does a surge of interest in a company's products tell you anything before its results?",
                     f"Not reliably. On the first companies studied, a surge in product attention in the "
                     f"weeks before results came with fewer beats of analysts' forecasts "
                     f"({earlier_beat['top']:.0%} against {earlier_beat['bottom']:.0%}). Across all "
                     f"{int(all_beat['events']):,} quarterly results of the companies with product pages "
                     f"it no longer holds: {all_beat['top']:.0%} against {all_beat['bottom']:.0%}, and in "
                     f"the companies added in November 2026 it pointed the other way.",
                     all_beat["t_stat"])
        )
        st.caption("Research results, updated monthly. Not investment advice.")

    with st.container(key="card_strategy"):
        st.subheader("The strategy")
        if chosen == "A":
            st.markdown(
                "At the end of every month:\n\n"
                "1. **Measure seven things for each company.** Four are about "
                "attention: whether the company's own Wikipedia page is unusually busy, whether "
                "views of it are rising, whether views of its product pages are rising, and whether "
                "its products are getting more attention than the company itself. Three are "
                "standard stock measures, so attention is not just standing in for something "
                "already known: the past year's share-price return, company size and recent "
                "volatility. Each is ranked against the other companies that month.\n"
                "2. **Turn them into one score per company** with a machine-learning model "
                "(gradient-boosted trees). The model learned how these measures related to the "
                "following month's return from past data only, and is retrained every January.\n"
                f"3. **Buy the 100 highest-scoring companies** (of the {group_size}), in equal amounts "
                "(or, in the size-weighted version, in proportion to their market value). 100 was chosen "
                "as a practical number before it was tested; earlier versions bought the top third.\n"
                "4. **Hold them for one month**, then repeat with the new scores. Trading costs of "
                "0.1% are paid on whatever changes."
            )
            st.markdown(
                "It does **not** sell anything short, and it does not use click-through or a "
                "bad-news filter: both were tested and made results worse."
            )
        else:
            st.markdown(f"Current version: **{chosen_name}**. See the plan linked below for details.")

    with st.container(key="card_growth"):
        st.subheader("What $100 would have become")
        weighting = st.segmented_control(
            "Invest in the picks", ["In equal amounts", "In proportion to company size"],
            default="In equal amounts", key="weighting") or "In equal amounts"
        size_weighted = weighting != "In equal amounts"
        shown = by_size if size_weighted else shown_run
        st.markdown(
            f"Following the strategy from {first + 1:%B %Y}: each month, buy the model's top 100 of "
            "the companies that were in the S&P 500 at the time, "
            + ("in proportion to their market value (no company above 15%), "
               if size_weighted else "in equal amounts, ")
            + "after trading costs. Compared with holding all of those companies the same way "
            "(the fair comparison) and with the S&P 500."

        )
        dates = pd.PeriodIndex(shown["month"], freq="M").to_timestamp(how="end").normalize() + pd.offsets.MonthEnd(1)
        start = dates[0] - pd.offsets.MonthEnd(1)
        lines = {
            "Strategy": (shown["net"], STRATEGY_COLOUR, 3.5),
            ("All index companies, by size" if size_weighted else "All index companies, equal amounts"):
                (shown["benchmark"], "#9aa5b1", 2),
            "S&P 500": (shown["spy"], "#0f1b2d", 1.5),
        }
        growth = go.Figure()
        for name, (returns, colour, width) in lines.items():
            value = pd.concat([pd.Series([100.0]), 100 * (1 + returns.reset_index(drop=True)).cumprod()])
            growth.add_trace(go.Scatter(
                x=[start, *dates], y=value, name=name, mode="lines", line=dict(color=colour, width=width),
                hovertemplate="$%{y:.0f}<extra>" + name + "</extra>",
            ))
        growth.update_layout(
            yaxis=dict(title="Value of $100 ($)", gridcolor=GRID), xaxis=dict(showgrid=False, hoverformat="%b %Y"),
            hovermode="x unified", height=380, legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0),
            margin=dict(l=10, r=10, t=40, b=10), plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)", font=dict(family="Inter, sans-serif"), dragmode=False, hoverlabel=HOVER_LABEL,
        )
        growth.update_xaxes(fixedrange=True)
        growth.update_yaxes(fixedrange=True)
        st.plotly_chart(growth, width="stretch", config=CHART_CONFIG)
        st.caption(f"Out of sample: the model behind each month's picks was trained only on earlier "
                   f"years. Only companies in the S&P 500 at the time can be picked or count in the "
                   f"average; companies that later left the index are still missing, which flatters "
                   f"every line a little. Using today's members, the top 100 would have turned $100 into "
                   f"${hindsight['growth_100']:.0f}, but that is hindsight.")

    with st.container(key="card_picks"):
        live = data["live_picks"]
        pick_month = pd.Period(live["month"].max())
        latest_month = live[live["month"] == live["month"].max()]
        # The latest record for the month (on 9 Nov 2026 the strategy switched to all companies)
        current = latest_month[latest_month["recorded_on"] == latest_month["recorded_on"].max()].sort_values("rank")
        names = universe.drop_duplicates("ticker").set_index("ticker")["company"]
        st.subheader(f"Current picks for {pick_month + 1:%B %Y}")
        SHOW_FIRST = 30
        st.html('<div class="ci-picks">' + "".join(
            f"<div>{names.get(t, t)} <span>{t}</span></div>" for t in current["ticker"].iloc[:SHOW_FIRST]) + "</div>")
        if len(current) > SHOW_FIRST:
            with st.expander(f"All {len(current)} picks (the {SHOW_FIRST} highest-scoring are shown above)"):
                st.html('<div class="ci-picks">' + "".join(
                    f"<div>{names.get(t, t)} <span>{t}</span></div>" for t in current["ticker"].iloc[SHOW_FIRST:])
                    + "</div>")
        recorded = pd.Timestamp(current["recorded_on"].iloc[0])
        timing = (f"recorded on {recorded:%-d %B %Y}, using data up to the end of {pick_month:%B}; "
                  f"the live record counts from the close on the next trading day, so no returns that "
                  f"had already happened are included")
        st.caption(f"Chosen at the end of {pick_month:%B %Y}, {timing}. Each month's "
                   f"picks are added to a permanent record and never changed, so the strategy's live "
                   f"track record can be checked later. Not investment advice.")

    with st.container(key="card_overview"):
        st.subheader("Everything we tested")
        st.markdown(
            "Every main strategy, measured the way a fund factsheet would, after trading costs. "
            "**Above the average** is the return above simply holding the same companies in equal "
            "amounts; **Sharpe** is return per unit of risk (higher is better; the S&P 500 is the "
            "yardstick); **worst fall** is the largest drop from a previous high. Two rows use "
            "today's index members for the whole period, which lets the model pick, with hindsight, "
            "companies that later soared into the index: they are shown only to make that visible. "
            "The two **short** strategies sell shares they do not own and profit when those shares "
            "fall; they are compared with shorting the average company, which loses money whenever "
            "the market rises."
        )
        overview = data["overview"]

        def overview_row(r) -> list[str]:
            hindsight = "today's members" in r.strategy
            reference = r.family == "Reference"
            judged = ("—" if reference else
                      '<span class="ci-chip no">Hindsight</span>' if hindsight else chip(r.t_stat))
            period = f"{pd.Period(r.first_month):%b %Y} – {pd.Period(r.last_month):%b %Y}"
            return [f'{r.strategy}<span class="sub">{r.description}. {period}</span>',
                    f'${r.growth_100:,.0f}<span class="sub">'
                    + ("shorting the avg" if r.family == "Short" else "avg")
                    + f' ${r.average_100:,.0f} · S&amp;P ${r.spy_100:,.0f}</span>',
                    f"{r.sharpe:.2f}", f"{r.worst_fall:.0%}",
                    "—" if reference else f"{r.excess * 100:+.2f}%<span class=\"sub\">t = {r.t_stat:.1f}</span>",
                    judged]

        st.html(html_table(
            ["Strategy", "$100 became", "Sharpe", "Worst fall", "Above average", "Verdict"],
            [overview_row(r) for r in overview.itertuples()],
            numeric={1, 2, 3, 4},
        ))
        st.caption("No strategy beats simply holding the companies, or the S&P 500, by more than "
                   "luck could explain once it is tested fairly. The plans, written before each test, "
                   "and every result are in the project's docs folder on GitHub.")

    with st.container(key="card_research"):
        st.subheader("Research detail")
        st.markdown(
            "How the results above were reached, in the order the work was done: the strategy was "
            "designed on 68 companies, checked on 44 more, then on every S&P 500 and Nasdaq-100 "
            "company and on the FTSE 100. Every test was written down before it was run; the plans "
            f"and full results are in the project's [docs folder on GitHub]({GITHUB_URL}/tree/main/docs)."
        )

    with st.expander("1. How the strategy was designed (first 68 companies)"):
        st.markdown(
            f"The strategy was designed on the first 68 companies. Five changes were "
            f"[planned and written down]({PLAN_URL}) before any were tested; none beat the original "
            f"model over 2022 to 2024, so the original was kept. "
            f"Each version was run on 2022 to 2024 and the best one chosen by a fixed rule (highest "
            f"return above the average company, after costs). Only then was it checked on 2025 to 2026."
        )
        rows = []
        for version in ["A", "B", "C", "D", "B_no_filter", "B_1m", "A_size",
                        "A_3m", "A_quarter", "A_quarter_3m"]:
            d = strategy[(strategy["version"] == version) & (strategy["period"] == "development")].iloc[0]
            f = strategy[(strategy["version"] == version) & (strategy["period"] == "final")].iloc[0]
            name = d["name"] + (" (chosen)" if d["chosen"] else "")
            rows.append([f"<b>{name}</b>" if d["chosen"] else name,
                         f"{d['excess'] * 100:+.2f}%", f"{d['excess_t']:.1f}",
                         f"{f['excess'] * 100:+.2f}%", f"{f['excess_t']:.1f}"])
        st.html(html_table(["Version", "2022–24: vs the 68", "t", "2025–26: vs the 68", "t"],
                           rows, numeric={1, 2, 3, 4}))
        st.markdown(
            "- **The bad-news filter hurt.** Companies whose price was falling while their "
            "attention rose tended to bounce back the next month, so skipping them removed good picks.\n"
            "- **Comparing within sectors hurt**: part of the signal seems to come from picking whole "
            "sectors, such as consumer brands with viral products.\n"
            "- **Holding for 3 months** cut trading costs by more than half, but lowered returns.\n"
            "- The 1-month check looks best in 2025–26, but it lost in 2022–24 and was not a "
            "candidate, so choosing it now would be picking results after seeing them.\n"
            "- **Weighted by company size** (planned separately, after the S&P 500 comparison): "
            "behind the 68 companies weighted by size in 2022–24, ahead in 2025–26.\n"
            "- **Robustness checks** (also planned first): holding the chosen picks for 3 months, "
            "buying only the top quarter, or both. All beat the average company in both periods, "
            "so the small edge does not depend on these choices. Holding for 3 months also cuts "
            "trading costs from about 0.10% to 0.04% a month."
        )
        longer = data["longer"].set_index("version")
        equal = longer.loc["A, equal amounts (vs 68 equal)"]
        st.markdown(
            f"- **Longer test from {pd.Period(equal['first_month']):%B %Y}** ({int(equal['months'])} "
            f"months, also planned first): the same pattern, with a smaller edge: "
            f"{equal['result'] * 100:+.2f}% a month above the average company (t = {equal['t_stat']:.1f}). "
            f"Product attention still beats company attention alone, and click-through still adds "
            f"nothing. More months did not make the result more certain, so the edge, if real, is small."
        )

    with st.expander("2. Checking it on 44 new companies"):
        st.markdown(
            f"Every test was first designed on 68 companies. In November 2026, 44 more "
            f"companies with 92 product pages were added and checked by the same rules, and the "
            f"same tests were [planned in advance]({REPLICATION_PLAN_URL}) and run once on them, with "
            f"every setting unchanged. A finding counts as replicated if it points the same way."
        )

        def row(finding: str, original: str, detail_test: str, detail: str, pct: bool,
                original_value: float) -> list[str]:
            """One finding: its value in the original 68 and the new 44, and whether it replicates
            (same direction), worked out from the current numbers."""
            r = replicated("new 44", detail_test, detail)
            value = f"{r['result'] * 100:+.2f}% a month" if pct else f"{r['result'] * 100:+.1f} pts"
            if abs(r["t_stat"]) < 0.5:
                outcome = "Does not replicate (about zero)"
            elif (r["result"] > 0) != (original_value > 0):
                outcome = "Does not replicate (opposite direction)"
            elif abs(r["t_stat"]) >= 2:
                outcome = "Replicates strongly"
            elif abs(r["result"]) < abs(original_value) / 2:
                outcome = "Same direction, much smaller"
            else:
                outcome = "Replicates"
            return [finding, original, f"{value} (t = {r['t_stat']:.1f})", outcome]

        strategy_68 = run["excess"]
        st.html(html_table(
            ["Finding", "Original 68", "44 new companies", "Verdict"],
            [row("Strategy beats its own average", f"{strategy_68.mean() * 100:+.2f}% a month (t = {excess_t:.1f})",
                 "strategy", "trained on this group", True, strategy_68.mean()),
             row("Products ahead of company (single signal)",
                 f"{sorts.loc['gap', 'long_short'] * 100:+.2f}% a month (t = {sorts.loc['gap', 't_stat']:.1f})",
                 "sort", "Gap (products vs company)", True, sorts.loc["gap", "long_short"]),
             row("Rising click-through (single signal)",
                 f"{sorts.loc['conversion_change', 'long_short'] * 100:+.2f}% a month "
                 f"(t = {sorts.loc['conversion_change', 't_stat']:.1f})",
                 "sort", "Click-through change", True, sorts.loc["conversion_change", "long_short"]),
             row("Product buzz before results means fewer beats",
                 f"{beat_sort['top_minus_bottom'] * 100:+.1f} pts (t = {beat_sort['t_stat']:.1f})",
                 "earnings", "beat: top minus bottom third", False, beat_sort["top_minus_bottom"])],
            numeric=set()))
        st.markdown(
            f"- **The earnings finding is the one that survives**: almost the same gap in the new "
            f"companies, and over all 112 companies together it is statistically significant "
            f"({all_beat['result'] * 100:+.1f} points, t = {all_beat['t_stat']:.1f}). It is weaker in "
            f"another version of the test, so it should still be read with care.\n"
            "- **The return results do not carry over**: the strategy's edge and the two promising "
            "signals were most likely luck in the original 68.\n"
            "- From the close on 10 November 2026 the live strategy covers every company in the "
            "universe (decided on 9 Nov 2026, before any of those returns existed); before that, its "
            "picks came from the first 68.\n"
            "- These figures are recomputed every day. The machine-learning results can move by "
            "about ±0.3% a month when Yahoo revises past prices or share counts, which is itself a "
            "sign that the edge is too small to rely on. The results as first run are recorded in "
            "the plan, linked above."
        )

    with st.expander("3. Every S&P 500 and Nasdaq-100 company"):
        st.markdown(
            f"On 9 November 2026 the universe grew from 112 companies to {group_size}: every S&P 500 "
            f"company and the Nasdaq-100. The same tests were [planned in advance]({BROAD_PLAN_URL}) and "
            f"run once on the {group_size - 112} new companies, every setting unchanged. Most of them "
            f"have no product pages on Wikipedia and are followed by their company page alone."
        )

        def broad_line(finding: str, test: str, detail: str, pct: bool = True) -> list[str]:
            cells = []
            for g in ["broad new", "broad new, with products"]:
                r = broad_row(g, test, detail)
                value = f"{r['result'] * 100:+.2f}%" if pct else f"{r['result'] * 100:+.1f} pts"
                cells.append(f"{value} (t = {r['t_stat']:.1f})")
            return [finding, *cells]

        st.html(html_table(
            ["Finding", "New companies", "New, with product pages"],
            [broad_line("Strategy beats its own average (a month)", "strategy", "equal amounts"),
             broad_line("Long-short, company attention only", "long-short", "company"),
             broad_line("Long-short, with product attention", "long-short", "products"),
             broad_line("Products getting more attention than the company", "sort", "Gap (products vs company)"),
             broad_line("Product buzz before results: change in beat rate", "earnings",
                        "beat: top minus bottom third", pct=False)],
            numeric={1, 2},
        ))
        st.markdown(
            "- **The strategy's edge in the new companies was mostly hindsight:** they are today's "
            "index members, including firms that joined because their shares soared. Counting only "
            "companies in the index at the time, the edge almost disappears (see the strategy plan).\n"
            "- **None of the product findings hold**, including the earnings one.\n"
            "- Many tests have now been run, so a t of about 2 is weaker evidence than it looks."
        )

    if "ftse" in data and len(data["ftse"]):
        with st.expander("4. The FTSE 100"):
            ftse = data["ftse"].set_index(["test", "detail"])
            ftse_monthly = data["ftse_monthly"]
            st.markdown(
                f"The same tests, [planned in advance]({FTSE_PLAN_URL}) and run once, on the "
                f"{universe.loc[universe['cohort'] == 'ftse', 'ticker'].nunique()} FTSE 100 companies not "
                "already tracked through a US listing, ranked among themselves. No record of past "
                "FTSE 100 membership was available, so today's members are used back to 2017: the "
                "strategy rows are flattered by hindsight, as they were in the US before correcting it."
            )

            def ftse_line(label: str, test: str, detail: str, pct: bool = True) -> list[str]:
                if (test, detail) not in ftse.index:
                    return [label, "n/a"]
                r = ftse.loc[(test, detail)]
                value = f"{r['result'] * 100:+.2f}%" if pct else f"{r['result'] * 100:+.1f} pts"
                return [label, f"{value} (t = {r['t_stat']:.1f})"]

            st.html(html_table(["Finding (UK)", "Result"], [
                ftse_line("Strategy beats its own average (a month; flattered)", "strategy",
                          "equal amounts (today's members)"),
                ftse_line("Long-short, company attention only", "long-short", "company"),
                ftse_line("Long-short, with product attention", "long-short", "products"),
                ftse_line("Products getting more attention than the company", "sort", "Gap (products vs company)"),
                ftse_line("Abnormal company attention", "sort", "Abnormal company attention"),
                ftse_line("Product buzz before results: change in beat rate", "earnings",
                          "beat: top minus bottom third", pct=False)], numeric={1}))
            equal = ftse_monthly[ftse_monthly["detail"] == "equal amounts (today's members)"]
            if len(equal):
                st.caption(f"$100 in the UK strategy became £{100 * (1 + equal['net']).prod():.0f}, against "
                           f"£{100 * (1 + equal['benchmark']).prod():.0f} for the 95 companies held equally and "
                           f"£{100 * (1 + equal['ftse_fund']).prod():.0f} for a FTSE 100 fund (with hindsight "
                           "in the company list).")

    with st.expander("5. Earnings announcements"):
        all_reaction = broad_row("all", "earnings", "reaction: top minus bottom third")
        card_beat, card_reaction = all_beat, all_reaction.rename({"result": "top_minus_bottom"})
        card_beat = card_beat.rename({"result": "top_minus_bottom"})
        st.markdown(
            f"The test [planned in advance]({EARNINGS_PLAN_URL}): for {int(card_beat['events']):,} "
            f"quarterly results of the {with_products} companies with product pages, from "
            f"{int(card_beat['months'])} quarters since "
            f"2018, measure how much "
            f"attention the company's product pages got from 35 to 6 days before the results date, "
            f"compared with the same days a year earlier, then see how the results went. The share-price "
            f"reaction is measured from the close 2 trading days before the results to the close 1 day after."
        )
        thirds = ["Products quieter than a year ago", "About the same", "Products much busier"]
        beat_chart = go.Figure(go.Bar(
            x=thirds, y=[card_beat["bottom"] * 100, card_beat["middle"] * 100, card_beat["top"] * 100],
            marker_color=["#9ec5f4", "#5598e7", "#1c5cab"],
            text=[f"{v:.1%}" for v in [card_beat["bottom"], card_beat["middle"], card_beat["top"]]],
            textposition="outside", hovertemplate="%{y:.1f}% beat estimates<extra></extra>",
        ))
        beat_chart.update_layout(
            yaxis=dict(title="Share beating analysts' estimates (%)", range=[0, 100], gridcolor=GRID),
            height=300, margin=dict(l=10, r=10, t=20, b=10), plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)", font=dict(family="Inter, sans-serif"), dragmode=False, hoverlabel=HOVER_LABEL,
        )
        beat_chart.update_xaxes(fixedrange=True)
        beat_chart.update_yaxes(fixedrange=True)
        st.plotly_chart(beat_chart, width="stretch", config=CHART_CONFIG)
        st.markdown(
            f"- **No reliable link:** {card_beat['top']:.1%} of companies with the busiest product pages "
            f"beat estimates, against {card_beat['bottom']:.1%} of the quietest (t = {card_beat['t_stat']:.1f}). "
            f"On the first companies studied the gap was larger ({earlier_beat['top']:.0%} against "
            f"{earlier_beat['bottom']:.0%}), but it did not hold on the companies added later.\n"
            f"- **No difference in the share-price reaction** around the results "
            f"({card_reaction['top_minus_bottom'] * 100:+.2f}%, t = {card_reaction['t_stat']:.1f}).\n"
            "- The first result was most likely luck, or particular to well-known consumer brands; "
            "on a broader set, product buzz says little about how results go."
        )

    with st.expander("6. Click-through: volatility and sectors"):
        clicks_tests = data["clickthrough"].set_index("signal")
        st.markdown(
            f"Two last questions where click-through might show something product attention cannot, "
            f"[planned in advance]({CLICKTHROUGH_PLAN_URL})."
        )
        st.html(html_table(
            ["Test", "Result", "t"],
            [["Does a big change in click-through predict a more volatile next month?",
              f"{clicks_tests.loc['abs_conversion_change', 'result']:+.3f}",
              f"{clicks_tests.loc['abs_conversion_change', 't_stat']:.1f}"],
             ["Do companies with high click-through do worse next month?",
              f"{clicks_tests.loc['conversion', 'result'] * 100:+.2f}% a month",
              f"{clicks_tests.loc['conversion', 't_stat']:.1f}"],
             ["The same, compared within sectors",
              f"{clicks_tests.loc['conversion vs sector', 'result'] * 100:+.2f}% a month",
              f"{clicks_tests.loc['conversion vs sector', 't_stat']:.1f}"]],
            numeric={1, 2},
        ))
        st.markdown(
            "Click-through does not predict volatility. The apparent underperformance of high "
            "click-through companies disappears within sectors: consumer staples (beer, nappies, "
            "soap) have by far the highest click-through and lagged the market from 2022. "
            "Click-through measures something real, how strongly readers link a product to the "
            "company behind it, but it does not predict returns."
        )

    with st.expander("7. Each signal on its own, and the long-short model"):
        st.markdown(
            "These tests buy the top third **and sell the bottom third**, a standard research "
            "measure of whether a signal separates winners from losers. They are not the strategy "
            "above, which only buys."
        )
        st.html(html_table(
            ["Signal", "Top minus bottom, a month", "t", "Verdict"],
            [[f'{SIGNAL_LABELS[sig]}<span class="sub">{SIGNAL_MEANINGS[sig]}</span>',
              f"{sorts.loc[sig, 'long_short'] * 100:+.2f}%",
              f"{sorts.loc[sig, 't_stat'] + 0:.1f}".replace("-0.0", "0.0"),
              chip(sorts.loc[sig, "t_stat"])] for sig in sorts.index],
            numeric={1, 2},
        ))
        st.html(html_table(
            ["Model version (2022–26)", "Top minus bottom, a month", "After costs", "t", "Verdict"],
            [[VERSION_LABELS[v], f"{model.loc[v, 'long_short'] * 100:+.2f}%",
              f"{model.loc[v, 'long_short_net'] * 100:+.2f}%", f"{model.loc[v, 't_stat']:.1f}",
              chip(model.loc[v, "t_stat"])] for v in model.index],
            numeric={1, 2, 3},
        ))
        st.image(str(PROJECT_DIR / "charts" / "sorts_next_month_returns.png"), width="stretch")

    with st.expander("Terms used on this page"):
        st.markdown(
            "- **Top 100:** each month the companies are ranked by the model and the best 100 are "
            "bought in equal amounts.\n"
            f"- **Average company:** buying all {group_size} in equal amounts; the fair "
            "comparison, because the strategy also uses equal amounts.\n"
            "- **Trading costs:** 0.1% of every amount bought or sold.\n"
            "- **t (confidence score):** how far the average result is from zero compared with how "
            "much it varies month to month. About 2 or more is unlikely to be luck; 1.5 to 2 is "
            "promising; 0.5 to 1.5 is positive but weak; below 0.5 is no effect.\n"
            "- **Years the model never saw:** the model is retrained each year on past data only, "
            "and tested on the following year."
        )

# ---- Track record -------------------------------------------------------------------
with track:
    track_daily = data["track_daily"]
    track_monthly = data["track_monthly"]
    names = universe.drop_duplicates("ticker").set_index("ticker")["company"]
    with st.container(key="card_track"):
        st.subheader("Live track record")
        st.markdown(
            "Every month, as soon as the previous month's data is complete, the strategy's picks "
            "are recorded and never changed afterwards. This page follows those recorded picks day "
            "by day: **bought in equal amounts at the close on the next trading day after they are "
            "recorded**, as a real investor could, and held to the end of the month, after 0.1% "
            "trading costs. "
            "Nothing here can be tuned with hindsight."
        )
        st.markdown(
            "**Starts on 10 November 2026**, with the first picks chosen from all the US companies the "
            "site follows. Picks recorded on 6 November, while the site still covered only the original "
            "68 companies, were a trial run during the build: they are kept in the published log but "
            "not counted here."
        )
        st.markdown(
            "**US-listed shares only.** The strategy picks from the US-listed companies the site follows "
            "and is compared with the S&P 500. British shares are tracked elsewhere on the site but left "
            "out here: the same approach did not work when tested on the FTSE 100, they trade in pounds "
            "and on different days, and they would need a different benchmark."
        )
        live_picks = data["live_picks"][data["live_picks"]["version"].str.contains("all companies")]
        if track_daily.empty:
            first = live_picks.iloc[0]
            st.info(f"The first picks were recorded on {pd.Timestamp(first['recorded_on']):%-d %B %Y} "
                    f"and are bought at the close on the next trading day. Results appear here from "
                    f"the trading day after that.")
        else:
            track_daily["date"] = pd.to_datetime(track_daily["date"])
            first_day, last_day_held = track_daily["date"].iloc[0], track_daily["date"].iloc[-1]
            m1, m2, m3 = st.columns(3)
            for column, key, label in [(m1, "strategy", "Strategy picks"),
                                       (m2, "average_company", "Average company"),
                                       (m3, "spy", "S&P 500")]:
                column.metric(label, f"${track_daily[key].iloc[-1]:,.2f}",
                              f"{track_daily[key].iloc[-1] / 100 - 1:+.2%} so far", border=True)
            st.caption(f"Value of $100 invested at the close on {first_day:%-d %B %Y}, as of the close "
                       f"on {last_day_held:%-d %B %Y}.")

            live_chart = go.Figure()
            for key, label, colour, width in [("strategy", "Strategy picks", STRATEGY_COLOUR, 3.5),
                                              ("average_company", "Average company", "#9aa5b1", 2),
                                              ("spy", "S&P 500", "#0f1b2d", 1.5)]:
                live_chart.add_trace(go.Scatter(
                    x=track_daily["date"], y=track_daily[key], name=label, mode="lines+markers",
                    line=dict(color=colour, width=width), marker=dict(size=5),
                    hovertemplate="$%{y:.2f}<extra>" + label + "</extra>",
                ))
            live_chart.add_hline(y=100, line_color="#888", line_width=1, line_dash="dot")
            live_chart.update_layout(
                yaxis=dict(title="Value of $100 ($)", gridcolor=GRID), xaxis=dict(showgrid=False, hoverformat="%-d %b %Y"),
                hovermode="x unified", height=340, legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0),
                margin=dict(l=10, r=10, t=40, b=10), plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)", font=dict(family="Inter, sans-serif"), dragmode=False, hoverlabel=HOVER_LABEL,
            )
            live_chart.update_xaxes(fixedrange=True)
            live_chart.update_yaxes(fixedrange=True)
            st.plotly_chart(live_chart, width="stretch", config=CHART_CONFIG)

            st.html(html_table(
                ["Month held", "Picks recorded on", "Strategy", "Average company", "S&P 500", "Status"],
                [[f"{pd.Period(r.month_held):%B %Y}", f"{pd.Timestamp(r.recorded_on):%-d %b %Y}",
                  f"{r.strategy:+.2%}", f"{r.average_company:+.2%}", f"{r.spy:+.2%}",
                  (f"Held to {pd.Timestamp(r.through):%-d %b}, then replaced by newer picks"
                   if r.complete and pd.Timestamp(r.through) < pd.Period(r.month_held).end_time.normalize()
                   - pd.offsets.BDay(1) else "Complete" if r.complete
                   else f"In progress, to {pd.Timestamp(r.through):%-d %b}")]
                 for r in track_monthly.itertuples()],
                numeric={2, 3, 4},
            ))
            st.caption("A few weeks, or even a few months, say almost nothing about whether the strategy "
                       "works: short-term returns are mostly noise. The record becomes meaningful after a "
                       "year or more.")

    # The live test of market-wide attention (docs/live_market_attention_plan.md)
    attention_weekly = data["attention_weekly"]
    if len(attention_weekly):
        with st.container(key="card_live_test"):
            st.subheader("Live test: does market-wide attention warn of weaker markets?")
            st.markdown(
                "Over 2016 to 2026, weeks when the typical company's Wikipedia page was unusually busy "
                "were followed by a weaker S&P 500 (t = −1.99, significant at 5%). Past data cannot test "
                "this again fairly, so a simple rule was fixed in advance and is followed here week by "
                f"week, from Friday 20 November 2026 ([the plan]({LIVE_TEST_PLAN_URL})). **Rule:** when the "
                "signal is above the 90th percentile of all earlier weeks, hold 50% S&P 500 and 50% cash "
                "for the next week; otherwise hold the S&P 500. Each decision is taken on the last trading day "
                "of the week; before then, the signal shown is the week so far."
            )
            latest_signal = attention_weekly.iloc[-1]
            decided = pd.Timestamp(latest_signal["decision_day"])
            high_now = str(latest_signal["high"]) == "True"
            status = "High" if high_now else "Normal"
            track_test = data["attention_track"]
            log = data["attention_log"]
            a1, a2, a3 = st.columns(3)
            before_start = " (before the test)" if decided < pd.Timestamp("2026-11-20") else ""
            a1.metric(f"Signal, {decided:%-d %b}{before_start}", status, border=True,
                      help=("Rule: 50% S&P 500, 50% cash. " if high_now else "Rule: 100% S&P 500. ")
                      + "Page views up to 2 days before that day, against each company's usual week.")
            if len(track_test):
                a2.metric("Rule, $100 became", f"${track_test['rule_100'].iloc[-1]:,.2f}", border=True)
                a3.metric("S&P 500, $100 became", f"${track_test['sp500_100'].iloc[-1]:,.2f}", border=True)
                st.caption(f"{len(track_test)} completed week(s), {int((track_test['sp500_weight'] < 1).sum())} "
                           f"of them high. The plan's first check is in November 2027.")
            else:
                a2.metric("Weeks recorded", f"{len(log)}", border=True)
                a3.metric("First check", "Nov 2027", border=True)
                st.caption("Results appear here once the first recorded week is complete. High weeks are "
                           "rare (about 1 in 10), so the test needs a year or more of new data.")

    with st.expander("Each month's recorded picks"):
        for (month, _), picks in live_picks.groupby(["month", "recorded_on"], sort=False):
            st.markdown(f"**Chosen at the end of {pd.Period(month):%B %Y}**, recorded on "
                        f"{pd.Timestamp(picks['recorded_on'].iloc[0]):%-d %B %Y}")
            st.html('<div class="ci-picks">' + "".join(
                f"<div>{names.get(t, t)} <span>{t}</span></div>" for t in picks.sort_values("rank")["ticker"])
                + "</div>")

# ---- Method & data -------------------------------------------------------------------
with method:
    with st.container(key="card_how"):
        st.subheader("How it works")
        st.markdown(
            f"1. **Universe:** every company in the S&P 500, the Nasdaq-100 and the FTSE 100, "
            f"{universe['ticker'].nunique()} in all. "
            f"{universe.loc[universe['product_article'].fillna('') != '', 'ticker'].nunique()} of them have "
            f"product pages on Wikipedia, checked by hand "
            f"({(universe['product_article'].fillna('') != '').sum()} pages, e.g. Novo Nordisk → Ozempic, "
            "SpaceX → Starlink, Games Workshop → Warhammer 40,000); the others are followed by their "
            "company page alone. London prices are in pounds; company sizes are compared in dollars.\n"
            "2. **Attention:** daily page views since 2017, and the monthly clickstream (how many "
            "readers clicked from which page to which) since November 2017.\n"
            "3. **Signals:** each company's attention compared with its own recent past, so large "
            "and small companies can be compared.\n"
            "4. **Tests:** portfolio sorts, risk-factor alpha (Fama-French 5 factors and "
            "momentum), and an out-of-sample machine-learning model, net of trading costs.\n"
            "5. **Automation:** every evening, after the US market close, a script on GitHub "
            "downloads the new data, "
            "recomputes everything and updates this site."
        )
    with st.container(key="card_timeframes"):
        st.subheader("Time frames")
        st.markdown("Every comparison on this site, and the period it covers.")
        st.html(html_table(
            ["Where", "What is measured", "Compared with", "Why this window"],
            [["Explorer: number cards", "Page views in the latest complete month",
              "Their average over the 6 months before", "Six monthly points define a stable normal; "
              "this is the window the strategy uses"],
             ["Explorer: click-through card", "Click-through in the latest month",
              "The month before", "Shows the most recent change"],
             ["Explorer: share price card", "Latest price (live in US trading hours, 15-min delay)",
              "The price 12 months earlier", "Long enough to see the trend"],
             ["Trending", "Views in the 7 most recent days of data", "The average week over the 8 weeks "
              "before", "Recent enough to catch sudden jumps without reaching into another season"],
             ["Trending: share price", "Latest week (close to close), and the latest trading day",
              "The S&P 500 over the same week", "Matches the attention week"],
             ["Strategy and research tests", "Attention signals at each month end", "The 6 months before; "
              "returns over the following month", "Set by the project brief; decided before testing"],
             ["Out-of-sample test", "January 2022 to the latest month", "Models trained only on earlier "
              "years, retrained each January", "Never judged on data the model has seen"],
             ["Earnings test", "Product views 35 to 6 days before each results date",
              "The same days a year earlier", "Year on year handles seasonal products; ends before "
              "previews of the results"],
             ["Track record", "From the close on the next trading day after picks are recorded",
              "The average company and the "
              "S&P 500 over the same days", "Only returns that had not happened yet"]],
            numeric=set(),
        ))
        st.caption("The 8-week Trending window is a display choice for spotting change; it is not a "
                   "tested trading signal.")

    left, right = st.columns(2)
    with left.container(key="card_sources"):
        st.subheader("Data sources")
        st.markdown(
            "- Wikimedia Pageviews API and Wikipedia clickstream\n"
            "- Yahoo Finance (via `yfinance`): share prices and share counts\n"
            "- Kenneth French's data library: risk factors\n"
            f"- Code and data: [{GITHUB_URL.removeprefix('https://')}]({GITHUB_URL})"
        )
    with right.container(key="card_limits"):
        st.subheader("Known limits")
        st.markdown(
            "- **About 9 years of data:** real but small effects are hard to prove, and most results "
            "did not hold when checked on fresh companies (see Results).\n"
            "- **Index membership:** the strategy results count only companies that were in the S&P 500 "
            "at the time, but companies that have since left the index are missing, which flatters "
            "them a little. The other tests use today's members back to 2017.\n"
            "- **Analysts' past estimates** on Yahoo are sometimes revised years later (161 were in "
            "one week of November 2026), which moves the earnings test.\n"
            "- **Wikipedia quirks:** renamed pages (old titles added up), automated traffic "
            "counted as human before 2020 (one-day spikes capped), clicks hidden when a link has "
            "10 or fewer in a month.\n"
            "- **Share counts** from Yahoo needed cleaning; market cap is accurate to a few percent.\n"
            "- **Today's product list** is used for the whole history, a mild form of hindsight.\n"
            "- **Model results move** by about ±0.3% a month when Yahoo revises past prices or share "
            "counts: the tree model is sensitive to small changes in how companies rank."
        )

# ---- Footer ---------------------------------------------------------------------------
st.html(f"""
<div class="ci-footer">
  <span>Curiosity Index &middot; Machine Learning for Factor Investing, emlyon business school, 2026</span>
  <span>{DISCLAIMER} &middot; <a href="{GITHUB_URL}" target="_blank">Code on GitHub</a></span>
</div>
""")
