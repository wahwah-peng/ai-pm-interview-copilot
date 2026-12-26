import logging
from html import escape

import streamlit as st

from .question_bank import filter_questions, published_questions


BANK_STYLE = """
<style>
.st-key-bank-list,.st-key-bank-detail {overflow-wrap:anywhere;}
.st-key-bank-filters {container-type:inline-size;}
.st-key-bank-filters [data-testid="stHorizontalBlock"] {
    flex-wrap:nowrap;gap:clamp(4px,1.5cqw,14px);min-width:0;
}
.st-key-bank-filters [data-testid="stColumn"] {min-width:0;}
.st-key-bank-filters .st-key-bank-search-area [data-testid="stForm"] {min-width:0;padding:0;}
.st-key-bank-filters [data-testid="stSelectbox"] [role="combobox"] {min-width:0;}
.st-key-bank-filters [data-testid="stSelectbox"] [data-baseweb="select"] > div {min-width:0;}
.st-key-bank-filters [data-testid="stSelectbox"] [data-baseweb="select"] > div > div:first-child {
    min-width:0;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;
}
.st-key-bank-filters [data-testid="stFormSubmitButton"] button {
    min-width:0;padding-inline:4px;white-space:nowrap;
}
.st-key-bank-rows {border:1px solid #dce3eb;border-radius:8px;background:#fff;overflow:hidden;}
.st-key-bank-rows [data-testid="stVerticalBlock"] {gap:0;}
.st-key-bank-rows [class*="st-key-bank-row-"] {position:relative;}
.st-key-bank-rows [class*="st-key-bank-row-"] + [class*="st-key-bank-row-"] {
    border-top:1px solid #dce3eb;
}
.bank-row-content {
    display:flex;align-items:center;justify-content:space-between;gap:12px;
    min-height:66px;padding:14px 18px;color:#1f2328;overflow-wrap:anywhere;
}
.bank-row-content p {margin:4px 0 0;color:#59626e;font-size:.82rem;}
.bank-row-arrow {color:#3d6fa8;font-size:20px;flex:none;}
.st-key-bank-rows [data-testid="stElementContainer"]:has([data-testid="stButton"]) {
    position:absolute;inset:0;width:100%;height:100%;
}
.st-key-bank-rows [data-testid="stButton"],.st-key-bank-rows [data-testid="stButton"] button {
    width:100%;height:100%;
}
.st-key-bank-rows [data-testid="stButton"] button {background:transparent;border:0;color:transparent;border-radius:0;}
.st-key-bank-rows [data-testid="stButton"] [data-testid="stMarkdownContainer"] {
    clip-path:inset(50%);position:absolute;width:1px;height:1px;overflow:hidden;
}
.st-key-bank-rows [class*="st-key-bank-row-"]:hover {background:#f5f8fc;}
.st-key-bank-rows [data-testid="stButton"] button:focus-visible {outline-offset:-3px;}
/* The ability selector first holds at 168px, then narrows when the search field reaches its target floor. */
.st-key-bank-filters [data-testid="stHorizontalBlock"]:not(.st-key-bank-search-area [data-testid="stHorizontalBlock"]) > [data-testid="stColumn"]:first-child {
    flex:0 0 clamp(62px,calc(100cqw - 230px),168px);
    width:clamp(62px,calc(100cqw - 230px),168px);
}
.st-key-bank-filters [data-testid="stHorizontalBlock"]:not(.st-key-bank-search-area [data-testid="stHorizontalBlock"]) > [data-testid="stColumn"]:last-child,
.st-key-bank-search-area [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child {
    flex:1 1 0;width:0;
}
.st-key-bank-search-area [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:last-child {
    flex:0 0 60px;width:60px;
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
        with st.container(key="bank-filters"):
            ability_col, search_col = st.columns([1, 3], vertical_alignment="bottom")
            with ability_col:
                st.selectbox("考察能力", list(abilities), format_func=abilities.__getitem__,
                             key="bank_ability_input", on_change=select_ability)
            with search_col, st.container(key="bank-search-area"), st.form("bank-search", border=False):
                keyword_col, submit_col = st.columns([4, 1], vertical_alignment="bottom")
                with keyword_col:
                    keyword = st.text_input("搜索题目或能力", key="bank_keyword_input",
                                            placeholder="例如：拍照、风险取舍")
                with submit_col:
                    submitted = st.form_submit_button("搜索", type="primary", width="stretch")
                if submitted:
                    st.session_state.bank_keyword = keyword
        results = filter_questions(questions, st.session_state.bank_ability,
                                   st.session_state.get("bank_keyword", ""))
        st.caption(f"共 {len(results)} 道题")
        if not results:
            st.info("没有找到符合条件的题目。")
            st.button("清除筛选", on_click=clear_filters)
        if results:
            with st.container(key="bank-rows"):
                for row in results:
                    metadata = " · ".join([*(item["name"] for item in row.abilities), row.source])
                    with st.container(key=f"bank-row-{row.id}-{row.version}"):
                        st.html(
                            '<div class="bank-row-content" aria-hidden="true">'
                            f'<div><strong>{escape(row.stem)}</strong><p>{escape(metadata)}</p></div>'
                            '<span class="bank-row-arrow">›</span></div>'
                        )
                        st.button(row.stem, key=f"bank-open-{row.id}-{row.version}", width="stretch",
                                  on_click=st.session_state.update,
                                  args=({"bank_selected": (row.id, row.version)},))
