import logging
import re
from uuid import uuid4

import streamlit as st

from .demo import MATERIALS
from .llm import ModelError
from .storage import Conflict
from .review_ui import review_html


STYLE = """
<style>
[data-testid="stMainBlockContainer"] {max-width: 1024px; padding-top: 4.25rem;}
[data-testid="stHeader"] {background: #F6F7F9;}
[data-testid="stTextArea"] textarea {background: white; border-radius: 8px;}
[data-testid="stVerticalBlockBorderWrapper"] {background: white; border-radius: 8px;}
[data-testid="stProgress"] {max-width: 246px;}
nav {display:flex; justify-content:space-between; flex-wrap:wrap; gap:12px;
     border-bottom:1px solid #E6E9ED; padding-bottom:16px;}
nav span {color:#59626E; font-size:14px;}
nav b {color:#3D6FA8;}
</style>
"""


NAVIGATION_STYLE = """
<style>
body:has(.workbench-switch[open]) {--workbench-nav:208px;}
body:has(.workbench-switch:not([open])) {--workbench-nav:60px;}
body:has(.workbench-switch) [data-testid="stMain"] {
    margin-left:var(--workbench-nav);
    width:calc(100% - var(--workbench-nav));
    max-width:calc(100% - var(--workbench-nav));
    min-width:0;
    box-sizing:border-box;
}
body:has(.workbench-switch) [data-testid="stMainBlockContainer"] {
    width:100%; min-width:0; box-sizing:border-box;
    padding-inline:clamp(12px, 3vw, 40px);
}
.workbench-nav {
    position:fixed;inset:3.75rem auto 0 0;width:var(--workbench-nav);z-index:20;
    padding:12px 8px;background:#fff;color:#1f2328;border-right:1px solid #e1e6ed;
    box-sizing:border-box;overflow-y:auto;
}
.workbench-switch summary {
    display:flex;align-items:center;justify-content:center;gap:8px;min-height:42px;
    border:1px solid #e1e6ed;border-radius:7px;cursor:pointer;list-style:none;
}
.workbench-switch summary::-webkit-details-marker {display:none;}
.workbench-switch summary:focus-visible {outline:1px solid #59626e;outline-offset:-2px;}
.workbench-switch:not([open]) .workbench-label,
body:has(.workbench-switch:not([open])) .st-key-workbench-links [data-testid="stMarkdownContainer"] {display:none;}
.st-key-workbench-links {position:fixed;top:8rem;left:18px;width:calc(var(--workbench-nav) - 26px);
    z-index:21;min-width:0;box-sizing:border-box;}
.st-key-prep-materials {container-type:inline-size;}
@container (max-width: 640px) {
    .st-key-prep-materials [data-testid="stHorizontalBlock"] {flex-direction:column;}
    .st-key-prep-materials [data-testid="stColumn"] {width:100%;min-width:0;flex:auto;}
}
@media(max-width:900px) {
    body:has(.workbench-switch[open]) {--workbench-nav:154px;}
}
@media(max-width:580px) {
    body:has(.workbench-switch[open]) {--workbench-nav:112px;}
    body:has(.workbench-switch:not([open])) {--workbench-nav:52px;}
}
body:has(.workbench-switch:not([open])) .st-key-workbench-links {left:6px;width:calc(var(--workbench-nav) - 12px);}
.workbench-switch summary {border:0;border-bottom:1px solid #dce3eb;border-radius:0;padding-bottom:12px;font-weight:700;}
input:focus,select:focus,textarea:focus {outline:none!important;box-shadow:none!important;}
[data-baseweb="input"]:focus-within,[data-baseweb="textarea"]:focus-within,
[data-baseweb="select"] > div:focus-within {border-color:#bac7d6!important;box-shadow:none!important;}
button:focus-visible,a:focus-visible,summary:focus-visible,
#question-bank :focus-visible {outline:1px solid #59626e!important;box-shadow:none!important;}
.review-layout .review-choice:focus-visible + label,
.review-layout .review-choice:focus-visible + label + label {outline:1px solid #59626e!important;}
</style>
<aside class="workbench-nav" aria-label="工作台模块">
    <details class="workbench-switch" open>
        <summary aria-label="展开或收起左侧导航" title="展开或收起左侧导航">
            <span aria-hidden="true">☰</span><strong class="workbench-label">面试工作台</strong>
        </summary>
    </details>
</aside>
"""


def action(work, busy_label):
    st.session_state.pop("error", None)
    try:
        with st.spinner(busy_label, show_time=True):
            work()
        st.session_state.pop("personal_cache", None)
        st.session_state.pop("practice_details", None)
    except ModelError:
        st.session_state.error = "模型生成失败，请重试。"
    except Conflict:
        st.session_state.error = "练习进度已更新，请按当前页面继续。"
    except Exception as exc:
        logging.warning("practice failure %s", type(exc).__name__)
        if getattr(exc, "sqlstate", None) == "42P01":
            st.session_state.error = "数据库缺少练习、能力卡或考察标准表。请按 README 在当前 Supabase 项目执行初始化及 V5 的 008 迁移。"
        else:
            st.session_state.error = "暂时无法读写练习，请稍后重试。"
    st.rerun()


def reset():
    for key in list(st.session_state):
        if key in {"practice_id", "error", "project", "jd", "company"} or key.startswith("answer_"):
            del st.session_state[key]


def edit_materials():
    st.session_state.pop("practice_id", None)
    st.session_state.pop("error", None)


def prep(workflow, data, practice_id, demo):
    st.title("准备练习")
    st.caption("粘贴一段脱敏项目经历和目标岗位 JD，开始一次项目深挖练习。")
    if demo and not data and st.button("填入脱敏演示案例"):
        st.session_state.update(MATERIALS)
    locked = data is not None
    if locked:
        for field, value in data["materials"].items():
            st.session_state[field] = value
    with st.container(key="prep-materials"):
        left, right = st.columns(2, gap="medium")
        with left:
            project = st.text_area("项目经历（必填）", key="project", height=320,
                                   placeholder="描述你的职责、行动和结果", disabled=locked)
        with right:
            jd = st.text_area("目标岗位 JD（必填）", key="jd", height=320,
                              placeholder="粘贴岗位职责和要求", disabled=locked)
    company = st.text_area("公司业务背景（选填）", key="company", height=120, disabled=locked)
    controls = st.empty()
    with controls.container():
        if locked:
            edited, retry = st.columns([3, 1])
            edited.button("修改材料", on_click=edit_materials)
            clicked = retry.button("重试生成", type="primary", width="stretch")
        else:
            _, start = st.columns([3, 1])
            clicked = start.button("开始练习", type="primary", width="stretch")
    if not clicked:
        return
    materials = {"project": project.strip(), "jd": jd.strip(), "company": company.strip()}
    if not locked:
        invalid = [label for key, label in (("project", "项目经历"), ("jd", "目标岗位 JD"))
                   if len(re.findall(r"[^\W_]", materials[key])) < 6
                   or len(set(re.findall(r"[^\W_]", materials[key]))) < 3]
        if invalid:
            st.warning("请补充有效内容：" + "、".join(invalid))
            return

    def start_practice():
        current_id = practice_id
        if current_id is None:
            current_id = str(uuid4())
            workflow.create(current_id, materials)
            st.session_state.practice_id = current_id
        workflow.advance(current_id)

    controls.empty()
    action(start_practice, "正在生成面试题")


def interview(workflow, data, practice_id):
    turn = data["turns"][-1]
    focus = data["focuses"][turn["focus"]]
    count = len(data["focuses"])
    position = turn["focus"] + 1
    answered = [item for item in data["turns"] if item["answer"]]
    _, center, _ = st.columns([1, 10, 1], gap="small")
    with center:
        st.subheader(f"考察点 {position} / {count}")
        st.progress(position / count)
        st.caption(f"当前考察点 · {focus['title']}")
        for item in answered:
            st.caption("追问 · 已回答" if item["depth"] else "主问题 · 已回答")
            st.text(item["question"])
            st.text(item["answer"])
            st.divider()

        controls = st.empty()
        with controls.container():
            answer = ""
            retry = submit = False
            if data["phase"] == "answer":
                with st.container(border=True):
                    st.caption(f"追问 {turn['depth']} / 2" if turn["depth"] else "主问题")
                    if turn["depth"]:
                        st.caption("主问题 · " + focus["question"])
                    st.text(turn["question"])
                    if turn.get("followup"):
                        st.caption("引用你的回答")
                        st.text(turn["followup"]["quote"])
                    answer = st.text_area("你的回答", key="answer_" + turn["id"], height=165)
            left, right = st.columns([3, 2])
            finish = left.button("结束并复盘", disabled=not answered)
            if data["phase"] == "next":
                retry = right.button("重试生成下一题", type="primary", width="stretch")
            else:
                submit = right.button("提交回答", type="primary", width="stretch")
        if finish:
            controls.empty()
            action(lambda: workflow.finish(practice_id), "正在生成复盘")
        if retry:
            controls.empty()
            action(lambda: workflow.advance(practice_id), "正在准备下一步")
        if submit:
            if not answer.strip():
                st.warning("请先填写回答。")
                return
            controls.empty()
            action(lambda: workflow.submit(practice_id, turn["id"], answer), "正在根据你的回答准备下一步")


def review(workflow, data, practice_id):
    st.title("面试复盘")
    if data["phase"] == "review":
        controls = st.empty()
        if controls.button("重试生成复盘", type="primary"):
            controls.empty()
            action(lambda: workflow.advance(practice_id), "正在生成复盘")
        return
    result = data["review"]
    with st.container(border=True):
        st.subheader("优先练习任务")
        st.text(result["priority"])
    st.html(review_html(data))
    from .collection_ui import collection_controls
    collection_controls(workflow.store, data, practice_id)
    st.button("开始新练习", type="primary", on_click=reset)


def render(workflow, demo):
    practice_id = st.session_state.get("practice_id")
    try:
        data = workflow.store.load(practice_id)[1] if practice_id else None
    except Exception as exc:
        logging.warning("practice load failure %s", type(exc).__name__)
        st.error("暂时无法读取练习，请重试。")
        st.button("重新读取")
        return
    phase = data["phase"] if data else "plan"
    step = 0 if phase == "plan" else 1 if phase in {"answer", "next"} else 2
    steps = ["准备练习", "模拟面试", "面试复盘"]
    breadcrumb = " → ".join(
        f"<b>{index + 1} {name}</b>" if index == step else f"{index + 1} {name}"
        for index, name in enumerate(steps)
    )
    st.html(STYLE + f"<nav><strong>AI 面试项目深挖助手</strong><span>{breadcrumb}</span></nav>")
    if demo:
        st.info("演示模式 · 使用固定题目与示例反馈，练习仅保存在当前会话。")
    if st.session_state.get("error"):
        st.error(st.session_state.error)
    if step == 0:
        prep(workflow, data, practice_id, demo)
    elif step == 1:
        interview(workflow, data, practice_id)
    else:
        st.html('<style>[data-testid="stMainBlockContainer"] {max-width:1184px;}</style>')
        review(workflow, data, practice_id)
