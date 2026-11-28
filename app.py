"""HAA-Balanced Streamlit app: entry point, navigation, stylesheet, top bar and control strip.

Run locally with:  streamlit run app.py
"""

import streamlit as st

from haa import ui

st.set_page_config(page_title="HAA-Balanced", layout="wide", initial_sidebar_state="collapsed")
ui.inject_css()

# No sidebar: pages are switched with the tabs in the top bar (DESIGN.md section 9.1)
PAGES = [
    st.Page("app_pages/0_Home.py", title="Home", default=True),
    st.Page("app_pages/1_Backtest.py", title="Backtest"),
    st.Page("app_pages/2_Robustness.py", title="Robustness"),
    st.Page("app_pages/3_Live_signal.py", title="Live"),
    st.Page("app_pages/4_Rebalance.py", title="Rebalance"),
    st.Page("app_pages/5_AI_analyst.py", title="AI Analyst"),
    st.Page("app_pages/6_Method.py", title="Method"),
]
# Pages that use the parameters get the control strip under the top bar
ANALYTICAL = {"Backtest", "Robustness", "Live", "Rebalance"}

current = st.navigation(PAGES, position="hidden")

# The parameters live in session state, so they persist across pages
params, use_latest = ui.params_from_store()
st.session_state["params"] = params
st.session_state["use_latest"] = use_latest

ui.topbar(PAGES, current, params, use_latest)        # includes the disclaimer, shown on every page
if current.title in ANALYTICAL:
    ui.control_strip(ui._slug(current))
if current.title != "Home":
    ui.entrance(current.title)
current.run()
