"""Shared fixtures: synthetic prices and the baseline snapshot."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from haa import config  # noqa: E402
from haa.data import load_snapshot  # noqa: E402


def make_prices(start="2010-01-01", end="2013-12-31", seed=0, vol=0.012):
    """Random-walk daily prices for all tickers on weekdays."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range(start, end)
    prices = {}
    for i, ticker in enumerate(config.ALL_TICKERS):
        drift = rng.normal(0.0002, 0.0004)
        daily_ret = rng.normal(drift, vol, len(days))
        prices[ticker] = 50 * (1 + i / 10) * np.cumprod(1 + daily_ret)
    return pd.DataFrame(prices, index=days)


@pytest.fixture
def synthetic_prices():
    return make_prices()


@pytest.fixture(scope="session")
def baseline_prices():
    if not config.BASELINE_FILE.exists():
        pytest.skip("data/prices_baseline.parquet not found; run scripts/update_prices.py --baseline")
    return load_snapshot(config.BASELINE_FILE)
