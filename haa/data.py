"""Loading price snapshots and turning daily prices into month-end prices."""

import pandas as pd
import yfinance as yf
from pandas.tseries.holiday import USFederalHolidayCalendar

from haa import config


def download_prices(start=config.START_DATE, end=config.END_DATE, tickers=None):
    """Download daily adjusted closes from Yahoo Finance.

    Same call as notebook section 3: auto_adjust=True, so prices include
    dividends and splits and their returns are total returns.
    """
    if tickers is None:
        tickers = config.ALL_TICKERS
    download = yf.download(tickers, start=start, end=end,
                           auto_adjust=True, progress=False)
    daily_prices = download["Close"][tickers]
    daily_prices.index = pd.DatetimeIndex(daily_prices.index).tz_localize(None)
    daily_prices.index.name = "Date"
    return daily_prices


def refresh_with_live(snapshot, days_back=30):
    """Snapshot plus the latest days from Yahoo Finance.

    Downloads only the last `days_back` days and puts them on top of the
    snapshot (newer values win). Raises if the download fails or is empty,
    so the caller can fall back to the snapshot.
    """
    start = (snapshot.index[-1] - pd.Timedelta(days=days_back)).date().isoformat()
    end = (pd.Timestamp.today().normalize() + pd.Timedelta(days=1)).date().isoformat()
    recent = download_prices(start=start, end=end, tickers=list(snapshot.columns))
    recent = recent.dropna(how="all")
    if recent.empty:
        raise RuntimeError("Yahoo Finance returned no prices")
    combined = pd.concat([snapshot.loc[snapshot.index < recent.index[0]], recent])
    return combined.sort_index()


def load_snapshot(path=config.BASELINE_FILE):
    """Read a daily price snapshot (parquet) saved by scripts/update_prices.py."""
    daily_prices = pd.read_parquet(path)
    daily_prices.index = pd.DatetimeIndex(daily_prices.index)
    return daily_prices.sort_index()


def last_trading_day_of_month(date):
    """Approximate last NYSE trading day of the month of `date`.

    Uses weekdays minus US federal holidays (pandas built-in calendar). This
    covers Memorial Day on 31 May; Good Friday on 31 March is not covered.
    """
    holidays = USFederalHolidayCalendar().holidays(start=date - pd.Timedelta(days=40),
                                                   end=date + pd.Timedelta(days=40))
    month_end = date + pd.offsets.MonthEnd(0)
    day = month_end
    while day.weekday() >= 5 or day in holidays:
        day = day - pd.Timedelta(days=1)
    return day


def drop_incomplete_last_month(daily_prices):
    """Remove the last month if the data stops before that month's last trading day.

    resample("ME").last() would otherwise treat a partial month (e.g. data up
    to 27 Nov) as a month-end. Returns (daily_prices, note); the note is None
    when nothing was removed. The baseline snapshot ends on a complete month,
    so it is never changed.
    """
    last_date = daily_prices.index[-1]
    if last_date >= last_trading_day_of_month(last_date):
        return daily_prices, None
    month = last_date.strftime("%Y-%m")
    trimmed = daily_prices.loc[daily_prices.index < pd.Timestamp(month + "-01")]
    note = (f"Month {month} is not complete yet (data up to {last_date.date()}), "
            f"so it is not used in the backtest.")
    return trimmed, note


def to_monthly(daily_prices):
    """Return (monthly_prices, dropped_months).

    Takes the last price of each month and drops every month where at least
    one ETF has no price yet, exactly as in notebook section 3. The dropped
    month-ends are returned so the caller can show them.
    """
    monthly_all = daily_prices.resample("ME").last()

    has_missing = monthly_all.isna().any(axis=1)
    dropped_months = []
    for d in monthly_all.index[has_missing]:
        dropped_months.append(d.date().isoformat())

    monthly_prices = monthly_all.dropna()
    return monthly_prices, dropped_months
