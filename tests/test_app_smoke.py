"""Smoke tests of the Streamlit pages with Streamlit's headless AppTest (no browser)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from haa import config

PAGES = ["app_pages/1_Backtest.py", "app_pages/2_Robustness.py", "app_pages/3_Live_signal.py",
         "app_pages/4_Rebalance.py", "app_pages/5_AI_analyst.py", "app_pages/6_Method.py",
         "app_pages/7_Origins.py"]
TITLES = {"app_pages/7_Origins.py": "Where HAA comes from"}
TIMEOUT = 180
APP = str(Path(__file__).resolve().parent.parent / "app.py")


def run_page(page, widget_values=None):
    """Run app.py, then the page.

    Sidebar values are set through session state before the first run: on a
    rerun with file-based st.navigation pages, AppTest runs only the page
    file and not app.py (the browser does run app.py), so widget clicks
    cannot be simulated here.
    """
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    for key, value in (widget_values or {}).items():
        at.session_state[key] = value
    at.run()
    if page != PAGES[0]:
        at.switch_page(page).run()
    return at


@pytest.fixture(autouse=True)
def need_snapshots():
    if not (config.BASELINE_FILE.exists() and config.LATEST_FILE.exists()):
        pytest.skip("price snapshots not found")


@pytest.mark.parametrize("page", PAGES)
def test_page_runs_with_baseline(page):
    at = run_page(page)
    assert not at.exception, [e.value for e in at.exception]
    expected_title = TITLES.get(page, page.split("/")[1].split("_", 1)[1].removesuffix(".py").replace("_", " "))
    assert at.title[0].value.lower() == expected_title.lower()


NON_BASELINE = {
    "w_top_n": 3, "w_canary": False, "w_rebalance": "Q", "w_execution": "next_day",
    "w_turnover": "drift", "w_latest": True, "w_lookbacks": [3, 12], "w_tc_bps": 25.0,
}


@pytest.mark.parametrize("page", PAGES[:4])
def test_page_runs_with_other_parameters(page):
    at = run_page(page, NON_BASELINE)
    assert not at.exception, [e.value for e in at.exception]
    params = at.session_state["params"]
    assert params.top_n == 3 and params.rebalance == "Q" and params.lookbacks == (3, 12)
    assert not params.is_baseline()


def test_display_period():
    at = run_page(PAGES[0], {"w_period": ("2015-01", "2020-12")})
    assert not at.exception, [e.value for e in at.exception]
    params = at.session_state["params"]
    assert (params.start, params.end) == ("2015-01", "2020-12")
    assert not params.is_baseline()
    assert not any("Matches prospectus" in str(el.proto) for el in at.sidebar)


def test_sidebar_defaults_are_the_baseline():
    at = run_page(PAGES[0])
    assert at.session_state["params"].is_baseline()
    assert any("Matches prospectus" in str(el.proto) for el in at.sidebar)
