import json
import logging
from dataclasses import asdict
from html import escape
from pathlib import Path

import streamlit as st

from .question_bank import published_questions


def render_bank(store):
    if store is None:
        st.title("题库")
        st.info("题库使用 Supabase 数据。请配置数据库后打开。")
        return
    try:
        questions = published_questions(store)
    except Exception as error:
        logging.warning("question bank read failure %s", type(error).__name__)
        st.title("题库")
        if getattr(error, "sqlstate", None) == "42P01":
            st.error("题库尚未初始化。请在 V3 使用的 Supabase 项目执行 README 中的迁移脚本。")
        else:
            st.error("暂时无法读取题库，请重试。")
        st.button("重试")
        return

    template = Path(__file__).with_name("bank_view.html").read_text(encoding="utf-8")
    payload = escape(json.dumps([asdict(question) for question in questions], ensure_ascii=False), quote=True)
    st.html(template.replace("__QUESTIONS__", payload, 1), unsafe_allow_javascript=True)
