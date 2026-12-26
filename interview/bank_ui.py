import logging

import streamlit as st

from .question_bank import filter_questions, published_questions


BANK_STYLE = """
<style>
.st-key-bank-list,.st-key-bank-detail {overflow-wrap:anywhere;}
.st-key-bank-list [data-testid="stButton"] button {
    justify-content:flex-start;text-align:left;white-space:normal;
}
</style>
"""


def select_ability():
    st.session_state.bank_ability = st.session_state.bank_ability_input


def clear_filters():
    for key in ("bank_ability", "bank_ability_input", "bank_keyword", "bank_keyword_input"):
        st.session_state.pop(key, None)


def render_bank(store):
    st.html(BANK_STYLE)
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

    selected = st.session_state.get("bank_selected")
    question = next((row for row in questions if (row.id, row.version) == selected), None)
    if question:
        with st.container(key="bank-detail"):
            st.button("‹ 返回题库", on_click=st.session_state.pop, args=("bank_selected", None))
            st.title(question.stem)
            primary, *secondary = (item["name"] for item in question.abilities)
            st.caption(f"主要能力：{primary}" + ("　次要能力：" + "、".join(secondary) if secondary else ""))
            st.subheader("考察要点")
            for number, point in enumerate(question.points, 1):
                st.text(f"{number}. {point}")
            st.subheader("回答思路")
            st.text(question.approach)
            with st.expander("参考答案"):
                st.text(question.answer)
            st.caption(f"来源：{question.source}")
        return
    if selected:
        st.session_state.pop("bank_selected", None)
        st.warning("这道题已更新或下架，请从列表重新打开。")

    abilities = {"": "全部能力"}
    for row in questions:
        for item in row.abilities:
            abilities.setdefault(item["id"], item["name"])
    if st.session_state.get("bank_ability") not in abilities:
        st.session_state.bank_ability = ""
        st.session_state.pop("bank_ability_input", None)

    st.session_state.setdefault("bank_ability_input", st.session_state.bank_ability)
    st.session_state.setdefault("bank_keyword_input", st.session_state.get("bank_keyword", ""))
    with st.container(key="bank-list"):
        st.title("题库")
        st.selectbox("考察能力", list(abilities),
                     format_func=abilities.__getitem__, key="bank_ability_input", on_change=select_ability)
        with st.form("bank-search", border=False):
            keyword = st.text_input("搜索题目或能力", key="bank_keyword_input",
                                    placeholder="例如：拍照、风险取舍")
            if st.form_submit_button("搜索", type="primary"):
                st.session_state.bank_keyword = keyword
        results = filter_questions(questions, st.session_state.bank_ability,
                                   st.session_state.get("bank_keyword", ""))
        st.caption(f"共 {len(results)} 道题")
        if not results:
            st.info("没有找到符合条件的题目。")
            st.button("清除筛选", on_click=clear_filters)
        for row in results:
            with st.container(border=True):
                st.button(row.stem, key=f"bank-open-{row.id}-{row.version}", width="stretch",
                          on_click=st.session_state.update, args=({"bank_selected": (row.id, row.version)},))
                st.caption(" · ".join([*(item["name"] for item in row.abilities), row.source]))
