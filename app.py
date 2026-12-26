import os

import streamlit as st

from interview.demo import DemoModel
from interview.llm import Model
from interview.retrieval import retrieve
from interview.storage import Memory, Postgres
from interview.ui import render
from interview.workflow import Workflow

st.set_page_config(page_title="AI 面试项目深挖助手", layout="wide")


def setting(key):
    if key in os.environ:
        return os.environ[key]
    try:
        return st.secrets.get(key, "")
    except FileNotFoundError:
        return ""


demo = str(setting("INTERVIEW_DEMO")).lower() in {"1", "true"}
if demo:
    if "demo_store" not in st.session_state:
        st.session_state.demo_store = Memory()
    store = st.session_state.demo_store
    model = DemoModel()
else:
    database, base, key, model_id = (
        setting(name) for name in ("DATABASE_URL", "LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
    )
    if not all((database, base, key, model_id)):
        st.title("AI 面试项目深挖助手")
        st.error("应用配置未完成。请在部署 Secrets 中配置数据库与模型连接。")
        st.stop()
    store = Postgres(database)
    model = Model(base, key, model_id, retrieve_cards=lambda materials: retrieve(store, materials))

render(Workflow(store, model), demo)
