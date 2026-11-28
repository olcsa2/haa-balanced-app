"""HAA-Balanced Streamlit app: entry point, navigation, stylesheet, top bar and sidebar.

Run locally with:  streamlit run app.py
"""

import streamlit as st

from haa import ui

st.set_page_config(page_title="HAA-Balanced backtest", layout="wide")
ui.inject_css()

pages = st.navigation([
    st.Page("app_pages/1_Backtest.py", title="Backtest", default=True),
    st.Page("app_pages/2_Robustness.py", title="Robustness"),
    st.Page("app_pages/3_Live_signal.py", title="Live signal"),
    st.Page("app_pages/4_Rebalance.py", title="Rebalance"),
    st.Page("app_pages/5_AI_analyst.py", title="AI analyst"),
    st.Page("app_pages/6_Method.py", title="Method"),
    st.Page("app_pages/7_Origins.py", title="Origins"),
])

# Skeleton while the sidebar runs the (cached) backtest for the current parameters
loading = st.empty()
loading.html(ui.skeleton())

# The sidebar is drawn here so the same parameters apply on every page
params, use_latest = ui.sidebar()
st.session_state["params"] = params
st.session_state["use_latest"] = use_latest

loading.empty()
ui.topbar(params, use_latest)       # includes the disclaimer, shown on every page
ui.entrance(pages.title)
pages.run()
