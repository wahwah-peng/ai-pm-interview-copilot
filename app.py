import os

import streamlit as st

from interview.auth import Auth, require_login, logout
from interview.bank_ui import render_bank
from interview.personal_ui import render_personal
from interview.llm import Model
from interview.retrieval import retrieve
from interview.storage import Postgres
from interview.ui import NAVIGATION_STYLE, render
from interview.workflow import Workflow

st.set_page_config(page_title="AI 面试项目深挖助手", layout="wide")


def setting(key):
    if key in os.environ:
        return os.environ[key]
    try:
        return st.secrets.get(key, "")
    except FileNotFoundError:
        return ""


database, base, key, model_id, auth_url, public_key = (
    setting(name) for name in ("DATABASE_URL", "LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL",
                              "SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY")
)
if not all((database, base, key, model_id, auth_url, public_key)):
    st.title("AI 面试项目深挖助手")
    st.error("应用配置未完成，请在部署 Secrets 配置数据库、模型和 Supabase Auth。")
    st.stop()
auth = Auth(auth_url, public_key)
user = require_login(auth)
record_source = "test" if user["email"].casefold() == setting("TEST_ACCOUNT_EMAIL").casefold() else "practice"
store = Postgres(database, user_id=user["id"], record_source=record_source)
model = Model(base, key, model_id, retrieve_cards=lambda materials: retrieve(store, materials))
demo = False


def practice_page():
    render(Workflow(store, model), demo)


def bank_page():
    render_bank(None if demo else store)


def history_page():
    render_personal(store, "history")


def mistakes_page():
    render_personal(store, "mistakes")


practice = st.Page(practice_page, title="模拟面试", icon=":material/play_arrow:", default=True)
bank = st.Page(bank_page, title="题库", icon=":material/library_books:", url_path="question-bank")
history = st.Page(history_page, title="历史练习", icon=":material/history:", url_path="history")
mistakes = st.Page(mistakes_page, title="错题本", icon=":material/bookmark:", url_path="mistakes")
page = st.navigation([practice, bank, history, mistakes], position="hidden")
st.html(NAVIGATION_STYLE)
with st.container(key="workbench-links"):
    st.page_link(practice, help="模拟面试", width="stretch")
    st.page_link(bank, help="题库", width="stretch")
    st.page_link(history, help="历史练习", width="stretch")
    st.page_link(mistakes, help="错题本", width="stretch")
    st.button("退出", on_click=logout, args=(auth,), help="退出并清空当前个人会话")
page.run()
