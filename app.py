"""HAA-Balanced Streamlit app: entry point, navigation, stylesheet and top bar.

Run locally with:  streamlit run app.py
"""

import streamlit as st

from haa import ui

st.set_page_config(page_title="HAA-Balanced", layout="wide", initial_sidebar_state="collapsed")
ui.inject_css()

# Pages are switched with the tabs in the top bar (no sidebar)
PAGES = [
    st.Page("app_pages/0_Story.py", title="Story", default=True),
    st.Page("app_pages/1_Backtest.py", title="Backtest"),
    st.Page("app_pages/2_Robustness.py", title="Robustness"),
    st.Page("app_pages/3_Live_signal.py", title="Live signal"),
    st.Page("app_pages/4_Rebalance.py", title="Rebalance"),
    st.Page("app_pages/5_AI_analyst.py", title="AI analyst"),
    st.Page("app_pages/6_Method.py", title="Method"),
]
current = st.navigation(PAGES, position="hidden")

# The top bar holds the assumptions panel, so the same parameters apply on every page.
# It also shows the disclaimer on every page.
params, use_latest = ui.topbar(PAGES, current)
st.session_state["params"] = params
st.session_state["use_latest"] = use_latest

ui.entrance(current.title)
current.run()
