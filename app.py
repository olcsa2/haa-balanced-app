"""HAA-Balanced Streamlit app: entry point, navigation, stylesheet, top bar and control strip.

Run locally with:  streamlit run app.py
"""

import streamlit as st

from haa import ui
from haa.content import load_copy

st.set_page_config(page_title="HAA-Balanced", page_icon="static/logo.png", layout="wide",
                   initial_sidebar_state="collapsed")
ui.inject_css()

# No sidebar: pages are switched with the tabs in the top bar (DESIGN.md 9.1).
# Tab labels come from content/home_copy.yaml.
FILES = ["app_pages/0_Home.py", "app_pages/1_Backtest.py", "app_pages/2_Robustness.py", "app_pages/3_Live_signal.py",
         "app_pages/4_Rebalance.py", "app_pages/5_AI_analyst.py", "app_pages/6_Method.py"]
TABS = load_copy()["topbar"]["tabs"]
PAGES = [st.Page(file, title=title, default=(i == 0)) for i, (file, title) in enumerate(zip(FILES, TABS))]
# Pages that use the parameters get the control strip under the top bar
ANALYTICAL = {"app_pages/1_Backtest.py", "app_pages/2_Robustness.py", "app_pages/3_Live_signal.py",
              "app_pages/4_Rebalance.py"}

current = st.navigation(PAGES, position="hidden")

# The parameters live in session state, so they persist across pages
params, use_latest = ui.params_from_store()
st.session_state["params"] = params
st.session_state["use_latest"] = use_latest

ui.topbar(PAGES, current, params, use_latest)        # includes the disclaimer, shown on every page
current_file = FILES[TABS.index(current.title)]
if current_file in ANALYTICAL:
    ui.control_strip(ui._slug(current))
if current_file != FILES[0]:
    ui.entrance(current.title)
current.run()
