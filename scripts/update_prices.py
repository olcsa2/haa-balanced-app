"""Download daily prices of all HAA tickers and save them as a parquet snapshot.

Usage:
    python scripts/update_prices.py              # data/prices_latest.parquet, up to today
    python scripts/update_prices.py --baseline   # data/prices_baseline.parquet, START_DATE to END_DATE

The baseline file is the frozen snapshot for the prospectus numbers. It is
never overwritten unless --force is given.
"""

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from haa import config            # noqa: E402
from haa.data import download_prices  # noqa: E402


def main():
    """Parse the arguments, download the prices and write the snapshot."""
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--baseline", action="store_true",
                        help="write the frozen baseline snapshot (START_DATE to END_DATE)")
    parser.add_argument("--force", action="store_true",
                        help="allow overwriting an existing baseline snapshot")
    args = parser.parse_args()

    if args.baseline:
        out_file = config.BASELINE_FILE
        end = config.END_DATE
        if out_file.exists() and not args.force:
            print(f"{out_file} already exists. Use --force to overwrite it.")
            sys.exit(1)
    else:
        out_file = config.LATEST_FILE
        end = (date.today() + timedelta(days=1)).isoformat()   # end is exclusive

    daily_prices = download_prices(start=config.START_DATE, end=end)
    if daily_prices.dropna(how="all").empty:
        print("Download returned no prices; nothing written.")
        sys.exit(1)

    print("First available daily price per ticker:")
    for ticker in daily_prices.columns:
        first = daily_prices[ticker].first_valid_index()
        if first is None:
            print(f"{ticker}: no data")
        else:
            print(f"{ticker}: {first.date()}")
    print(f"Last date: {daily_prices.index[-1].date()} ({len(daily_prices)} trading days)")

    config.DATA_DIR.mkdir(exist_ok=True)
    daily_prices.to_parquet(out_file)
    print(f"Saved {out_file}")


if __name__ == "__main__":
    main()
