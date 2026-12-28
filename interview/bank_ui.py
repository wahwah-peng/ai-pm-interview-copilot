import json
import logging
import time
from dataclasses import asdict
from html import escape
from pathlib import Path

import streamlit as st

from .abilities import framework_from_catalog
from .question_bank import published_questions


def render_bank(store):
    if store is None:
        st.title("题库")
        st.info("题库使用 Supabase 数据。请配置数据库后打开。")
        return
    try:
        catalog = store.load_catalog()
        cached = st.session_state.get("bank_cache")
        if not cached or cached.get("revision") != "5.0" or cached["owner"] != store.user_id or time.time() - cached["at"] >= 120:
            questions = published_questions(store)
            st.session_state.bank_cache = {"owner": store.user_id, "at": time.time(), "questions": questions, "revision": "5.0"}
        else:
            questions = cached["questions"]
    except Exception as error:
        logging.warning("question bank read failure %s", type(error).__name__)
        st.title("题库")
        if getattr(error, "sqlstate", None) == "42P01":
            st.error("题库尚未初始化。请在当前 Supabase 项目执行 README 中的 007、008 迁移脚本。")
        else:
            st.error("暂时无法读取题库，请重试。")
        st.button("重试")
        return

    template = Path(__file__).with_name("bank_view.html").read_text(encoding="utf-8")
    data = {"questions": [asdict(question) for question in questions], "framework": framework_from_catalog(catalog)}
    payload = escape(json.dumps(data, ensure_ascii=False), quote=True)
    st.html(template.replace("__QUESTIONS__", payload, 1), unsafe_allow_javascript=True)
