import logging

import streamlit as st

from .abilities import framework_from_catalog
from .personal import collect, collection_draft


def collection_controls(store, practice, practice_id):
    framework = framework_from_catalog(store.load_catalog())
    st.subheader("收录本次需要解决的问题")
    for turn in practice["turns"]:
        if not turn.get("answer"):
            continue
        with st.expander(turn["question"]):
            draft = collection_draft(practice, turn)
            prefix = f"collect_{practice_id}_{turn['id']}"
            dimensions = list(framework)
            dimension = st.selectbox(
                "能力维度", dimensions, index=dimensions.index(draft["dimension_id"]),
                format_func=lambda key: framework[key][0], key=prefix + "_dimension",
            )
            abilities = framework[dimension][1]
            initial = draft["ability_id"] if draft["ability_id"] in abilities else next(iter(abilities))
            ability = st.selectbox(
                "具体能力", list(abilities), index=list(abilities).index(initial),
                format_func=abilities.__getitem__, key=prefix + "_" + dimension,
            )
            with st.form(prefix):
                problem = st.text_area("本次主要问题", value=draft["problem"])
                improvement = st.text_area("改进建议", value=draft["improvement"])
                quote = st.text_area("原句证据（选填，需逐字来自回答）", value=draft["quote"])
                note = st.text_area("我的笔记（选填）")
                submitted = st.form_submit_button("加入错题本", type="primary")
            if submitted:
                try:
                    collect(store, practice_id, turn["id"], {
                        "dimension_id": dimension, "ability_id": ability, "problem": problem,
                        "improvement": improvement, "quote": quote, "note": note,
                    })
                    st.session_state.pop("personal_cache", None)
                    st.success("已加入错题本。重复收录会沿用已有条目。")
                except ValueError as error:
                    st.warning(str(error))
                except Exception as error:
                    logging.warning("collection failure %s", type(error).__name__)
                    st.error("暂时无法收录，内容保留，请重试。")
