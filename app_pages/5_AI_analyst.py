"""AI analyst page: ask questions in plain language; Claude answers by running the backtest engine."""

import hmac
import threading
from datetime import date

import anthropic
import streamlit as st

from haa import agent, ui

SESSION_LIMIT = 15
STARTERS = [
    "What if we hold the top 3 and switch the canary off since 2015?",
    "Why was the portfolio defensive in 2022?",
    "How much do costs matter?",
]

ui.page_header("05 — AI analyst", "AI analyst",
               "Ask questions about the strategy in plain language. The analyst (Claude, by Anthropic) "
               "can only run this app's backtest engine and reports the numbers it returns. "
               "Every calculation it ran is shown below its answer.")


def secret(name, default=None):
    """Read a Streamlit secret; missing secrets file or key -> default."""
    try:
        return st.secrets.get(name, default)
    except Exception:          # no secrets.toml at all
        return default


@st.cache_resource
def daily_counter():
    """Process-wide counter of analyst messages per day (shared by all users)."""
    return {"day": date.today(), "count": 0, "lock": threading.Lock()}


def take_daily_slot(limit):
    """Count one message; False if today's limit is reached."""
    counter = daily_counter()
    with counter["lock"]:
        if counter["day"] != date.today():
            counter["day"] = date.today()
            counter["count"] = 0
        if counter["count"] >= limit:
            return False
        counter["count"] += 1
        return True


api_key = secret("ANTHROPIC_API_KEY")
password = secret("APP_PASSWORD")
if not api_key or not password:
    ui.analyst_closed_panel(STARTERS)
    st.stop()

model = secret("ANTHROPIC_MODEL", agent.DEFAULT_MODEL)
daily_limit = int(secret("DAILY_MESSAGE_LIMIT", 100))

# ---------- password gate ----------
if not st.session_state.get("ai_unlocked"):
    entered = st.text_input("Password", type="password",
                            help="The analyst uses a paid API, so access is limited.")
    if entered:
        if hmac.compare_digest(entered, str(password)):
            st.session_state["ai_unlocked"] = True
            st.rerun()
        else:
            st.error("Wrong password.")
    st.stop()

st.session_state.setdefault("ai_history", [])   # messages sent to the API (append-only)
st.session_state.setdefault("ai_log", [])       # what is shown on the page
st.session_state.setdefault("ai_count", 0)

# ---------- conversation so far ----------
desk = st.container(key="ai_desk")
for entry in st.session_state["ai_log"]:
    with desk.chat_message(entry["role"]):
        st.markdown(entry["text"])
        for call in entry.get("tool_calls", []):
            with st.expander(ui.tool_chip_label(call["name"], call["input"])):
                st.caption("Parameters")
                st.json(call["input"] or {})
                st.caption("Result")
                st.json(call["result"])

remaining = SESSION_LIMIT - st.session_state["ai_count"]
st.html(f'<p class="footnote">Model: {model} · Questions left in this session: '
        f"{remaining} of {SESSION_LIMIT}</p>")

# ---------- new question ----------
question = None
if not st.session_state["ai_log"]:
    with st.container(key="starters", horizontal=True):
        for starter in STARTERS:
            if st.button(starter, type="tertiary"):
                question = starter
typed = st.chat_input("Ask about the strategy...", disabled=remaining <= 0)
if typed:
    question = typed

if question and remaining <= 0:
    st.warning("This session has reached its question limit.")
    question = None

if question:
    if not take_daily_slot(daily_limit):
        st.warning("The analyst has reached today's message limit. Please try again tomorrow.")
        st.stop()
    st.session_state["ai_count"] += 1
    st.session_state["ai_log"].append({"role": "user", "text": question})
    with st.chat_message("user"):
        st.markdown(question)

    client = anthropic.Anthropic(api_key=api_key)
    with st.chat_message("assistant"):
        with st.spinner("Running the numbers..."):
            try:
                text, calls = agent.answer(
                    client, model, st.session_state["ai_history"], question,
                    backtest=ui.cached_backtest,
                    load_latest_prices=lambda: ui.load_prices(use_latest=True),
                )
            except anthropic.AuthenticationError:
                text, calls = "The API key is not valid. Please tell the app owner.", []
            except anthropic.RateLimitError:
                text, calls = "The API is busy right now. Please try again in a minute.", []
            except anthropic.APIStatusError as error:
                text, calls = f"The API returned an error ({error.status_code}). Please try again.", []
            except anthropic.APIConnectionError:
                text, calls = "Could not reach the API. Please try again.", []
    st.session_state["ai_log"].append({"role": "assistant", "text": text, "tool_calls": calls})
    st.rerun()

st.html('<p class="footnote">The analyst can make mistakes. Check important numbers on the Backtest '
        f"and Robustness pages. {ui.DISCLAIMER}</p>")
