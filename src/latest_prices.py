"""
Curiosity Index - helper: make sure the newest day of prices is there and finished.

For some hours after midnight UTC, Yahoo's daily price table can have an empty
closing price for the day that has just ended, although its live quote has it.
When that happened to SPY, the nightly update lost the whole day. This fills
the gap with the closing price from the quote.

It also drops today's row while the US market is still open: that price is
not a closing price yet.

Used by fetch_prices.py and fetch_market_cap.py. The newest price needs no
adjustment for dividends or splits, as adjusted prices are measured from it.
"""

import pandas as pd
from yfinance.data import YfData

QUOTE_URL = "https://query1.finance.yahoo.com/v7/finance/quote"
BATCH = 200       # tickers per request
MAX_AGE_DAYS = 5  # an older quote is a company no longer traded, not a gap


def fetch_quotes(tickers: list[str]) -> dict[str, dict]:
    """Yahoo's latest quote for each ticker (tickers it no longer knows are left out)."""
    quotes = {}
    for i in range(0, len(tickers), BATCH):
        response = YfData().get(QUOTE_URL, params={"symbols": ",".join(tickers[i : i + BATCH])})
        response.raise_for_status()
        quotes.update({q["symbol"]: q for q in response.json()["quoteResponse"]["result"]})
    return quotes


def complete_latest_day(prices: pd.DataFrame, volume: pd.DataFrame | None = None,
                        quotes: dict | None = None, now: pd.Timestamp | None = None,
                        benchmark: str = "SPY") -> tuple[pd.DataFrame, pd.DataFrame | None]:
    """Fill missing closing prices of the newest day, and drop a US day still in progress.
    Prices already there are never changed. If the quotes fail, returns the data as it was."""
    if quotes is None:
        try:
            quotes = fetch_quotes(sorted({*prices.columns, benchmark}))
        except Exception as error:
            print(f"  latest quotes not available ({error}); newest day not checked")
            return prices, volume
    now = now if now is not None else pd.Timestamp.now(tz="UTC")
    prices = prices.copy()
    volume = volume.copy() if volume is not None else None

    filled = 0
    for ticker in prices.columns:
        quote = quotes.get(ticker, {})
        price, when = quote.get("regularMarketPrice"), quote.get("regularMarketTime")
        if not price or not when or quote.get("marketState") == "REGULAR":
            continue  # no quote, or the market is open: not a closing price
        moment = pd.Timestamp(when, unit="s", tz="UTC")
        day = moment.tz_convert(quote["exchangeTimezoneName"]).tz_localize(None).normalize()
        last = prices[ticker].last_valid_index()
        if last is None or day <= last or now - moment > pd.Timedelta(days=MAX_AGE_DAYS):
            continue  # already there, or no longer traded
        prices.loc[day, ticker] = price
        if volume is not None:
            volume.loc[day, ticker] = quote.get("regularMarketVolume")
        filled += 1
    prices = prices.sort_index()
    volume = volume.sort_index() if volume is not None else None
    if filled:
        print(f"  filled the newest closing price from Yahoo's quote for {filled} tickers")

    us = quotes.get(benchmark, {})
    if us.get("marketState") == "REGULAR":
        today = now.tz_convert("America/New_York").tz_localize(None).normalize()
        print(f"  the US market is open: {today.date()} left out until it closes")
        prices = prices[prices.index < today]
        volume = volume[volume.index < today] if volume is not None else None
    return prices, volume
