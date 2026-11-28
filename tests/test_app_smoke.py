"""Smoke tests of the Streamlit pages with Streamlit's headless AppTest (no browser)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from haa import config

HOME = "app_pages/0_Home.py"
PAGES = ["app_pages/1_Backtest.py", "app_pages/2_Robustness.py", "app_pages/3_Live_signal.py",
         "app_pages/4_Rebalance.py", "app_pages/5_AI_analyst.py", "app_pages/6_Method.py"]
TITLES = {"app_pages/3_Live_signal.py": "Live signal", "app_pages/5_AI_analyst.py": "AI analyst"}
TIMEOUT = 180
APP = str(Path(__file__).resolve().parent.parent / "app.py")


def run_page(page, stored_values=None):
    """Run app.py (Home is the default page), then switch to `page`.

    Parameters are set through their store keys (p_...) before the first run,
    the same values the Adjust panel writes.
    """
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    for key, value in (stored_values or {}).items():
        at.session_state[key] = value
    at.run()
    if page != HOME:
        at.switch_page(page).run()
    return at


def html_text(at):
    """All st.html output of the run (top bar, badge, chips, tables) as one string."""
    return " ".join(str(el.proto) for el in at.get("html"))


@pytest.fixture(autouse=True)
def need_snapshots():
    if not (config.BASELINE_FILE.exists() and config.LATEST_FILE.exists()):
        pytest.skip("price snapshots not found")


def test_home_runs():
    at = run_page(HOME)
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state["params"].is_baseline()
    text = html_text(at)
    assert "Educational backtest. Not investment advice." in text      # disclaimer in the top bar
    assert "Matches prospectus" in text


@pytest.mark.parametrize("page", PAGES)
def test_page_runs_with_baseline(page):
    at = run_page(page)
    assert not at.exception, [e.value for e in at.exception]
    expected_title = TITLES.get(page, page.split("/")[1].split("_", 1)[1].removesuffix(".py").replace("_", " "))
    assert at.title[0].value.lower() == expected_title.lower()


NON_BASELINE = {
    "p_top_n": 3, "p_canary": False, "p_rebalance": "Q", "p_execution": "next_day",
    "p_turnover": "drift", "p_latest": True, "p_lookbacks": [3, 12], "p_tc_bps": 25.0,
}


@pytest.mark.parametrize("page", PAGES[:4])
def test_page_runs_with_other_parameters(page):
    at = run_page(page, NON_BASELINE)
    assert not at.exception, [e.value for e in at.exception]
    params = at.session_state["params"]
    assert params.top_n == 3 and params.rebalance == "Q" and params.lookbacks == (3, 12)
    assert not params.is_baseline()
    text = html_text(at)
    assert "Top 3" in text                              # the control strip shows the setting
    assert "settings differ from prospectus" in text    # the badge counts the differences
    assert "Top N: 3 (prospectus 4)" in text


def test_parameters_persist_across_pages():
    at = run_page(HOME, {"p_top_n": 2})
    at.switch_page(PAGES[0]).run()
    at.switch_page(PAGES[5]).run()                      # Method has no controls
    at.switch_page(PAGES[1]).run()
    assert at.session_state["params"].top_n == 2


def test_display_period():
    at = run_page(PAGES[0], {"p_period": ("2015-01", "2020-12")})
    assert not at.exception, [e.value for e in at.exception]
    params = at.session_state["params"]
    assert (params.start, params.end) == ("2015-01", "2020-12")
    assert not params.is_baseline()
    assert "Matches prospectus" not in html_text(at)


def test_top_bar_has_every_page():
    at = run_page(HOME)
    links = " ".join(str(el.proto) for el in at.get("page_link"))
    for title in ["Home", "Backtest", "Robustness", "Live", "Rebalance", "AI Analyst", "Method"]:
        assert title in links, title
