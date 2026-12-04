"""Universe, baseline parameters and fixed settings of HAA-Balanced.

These values must match section 2 of the notebook (GroupDD_HAA-Balanced_Notebook.ipynb).
"""

from pathlib import Path

# Sample dates used for the prospectus. END_DATE is exclusive in yfinance.
START_DATE = "2007-05-01"   # BIL launched on 2007-05-30, VEA on 2007-07-26
END_DATE = "2026-10-31"

# Strategy settings (baseline)
TOP_N = 4                   # number of offensive assets held (1/TOP_N each)
LOOKBACKS = (1, 3, 6, 12)   # momentum lookback windows in months
TC_BPS = 10                 # transaction cost in bp per dollar traded (buys and sells)

# ETF groups
OFFENSIVE = ["SPY", "IWM", "VEA", "VWO", "VNQ", "DBC", "IEF", "TLT"]
DEFENSIVE = ["BIL", "IEF"]
CANARY = "TIP"
BENCHMARKS = ["SPY", "AGG"]
RF_TICKER = "BIL"           # 1-3 month T-bill ETF used as the risk-free rate

ALL_TICKERS = sorted(set(OFFENSIVE + DEFENSIVE + [CANARY] + BENCHMARKS))

# Names of the return series, as in the notebook tables
HAA_GROSS = "HAA (gross)"
HAA_NET = "HAA (net)"
BENCH_6040 = "60/40 SPY/AGG"
BENCH_SPY = "SPY"

# Stress periods for the crisis table (notebook section 12)
CRISES = {
    "GFC (partial): Aug 2008 - Mar 2009": ("2008-08", "2009-03"),
    "COVID: Feb - Apr 2020": ("2020-02", "2020-04"),
    "Inflation/rates: Jan - Dec 2022": ("2022-01", "2022-12"),
}

# Cost levels for the cost table (notebook section 11)
COST_LEVELS_BPS = [0, 5, 10, 25, 50]

# Price snapshots
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
BASELINE_FILE = DATA_DIR / "prices_baseline.parquet"
LATEST_FILE = DATA_DIR / "prices_latest.parquet"
