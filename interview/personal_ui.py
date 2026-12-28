import logging
import time
from copy import deepcopy
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from .abilities import framework_from_catalog
from .personal import collect, collection_draft, load_personal, update_mistake
from .review_ui import review_html
from .storage import Conflict

personal_component = components.declare_component("personal_workspace", path=str(Path(__file__).with_name("personal_view")))


def history_payload(records):
    output = []
    for record in records:
        entry = {key: record[key] for key in ("id", "created")}
        data = record["practice"]
        project = data.get("materials", {}).get("project", "").strip()
        entry["title"] = project.splitlines()[0][:90] if project else "项目练习"
        entry["phase"] = data.get("phase", "")
        entry["turns"] = [turn for turn in data.get("turns", []) if turn.get("answer")]
        if data.get("phase") == "complete" and data.get("review"):
            entry["priority"] = data["review"].get("priority", "")
            entry["turns"] = deepcopy(entry["turns"])
            for turn in entry["turns"]:
                single = deepcopy(data)
                feedback = next((item for item in data["review"]["items"] if item["turn_id"] == turn["id"]), None)
                if feedback:
                    single["review"]["items"] = [feedback]
                    html = review_html(single)
                    suffix = turn["id"].replace("-", "")
                    for name in ("review-question-", "review-close-note", "review-selected-note"):
                        html = html.replace(name, name + suffix + "-")
                    turn["review_html"] = html
                    turn["draft"] = collection_draft(data, turn)
        output.append(entry)
    return output


def render_personal(store, page):
    try:
        catalog = store.load_catalog()
        cache = st.session_state.setdefault("personal_cache", {})
        cache_key = (store.user_id, page)
        cached = cache.get(cache_key)
        if not cached or time.time() - cached["at"] >= 60:
            practices, mistakes = load_personal(store, page)
            cache[cache_key] = {"at": time.time(), "practices": practices, "mistakes": mistakes}
        else:
            practices, mistakes = cached["practices"], cached["mistakes"]
        details = st.session_state.setdefault("practice_details", {})
        practices = [
            details[(store.user_id, item["id"])]["data"]
            if (store.user_id, item["id"]) in details and
               time.time() - details[(store.user_id, item["id"])]["at"] < 60
            else item for item in practices
        ]
    except Exception as error:
        logging.warning("personal read failure %s", type(error).__name__)
        st.error("暂时无法读取个人记录。请检查 V4 及 V5 数据迁移后重试。")
        st.button("重新读取个人记录")
        return
    for mistake in mistakes if page == "mistakes" else []:
        if "review_html" in mistake:
            continue
        snapshot = mistake["data"]
        turn = {"id": mistake["turn_id"], "focus": 0, "depth": 0,
                "question": snapshot["question"], "answer": snapshot["answer"]}
        mistake["review_html"] = review_html({
            "turns": [turn], "focuses": [snapshot["focus"]],
            "review": {"items": [snapshot["feedback"]]},
        })
    response_key = f"personal_response_{page}"
    response = st.session_state.get(response_key)
    command = personal_component(
        page=page, practices=practices, mistakes=mistakes,
        framework=framework_from_catalog(catalog), response=response, key=f"personal_component_{page}", default=None,
    )
    if not isinstance(command, dict) or not isinstance(command.get("request_id"), str):
        return
    if response and command["request_id"] == response["request_id"]:
        return
    result = {"request_id": command["request_id"]}
    try:
        operation = command.get("operation")
        if operation == "load_practice":
            _, data = store.load(command["practice_id"])
            summary = next((row for row in practices if row["id"] == command["practice_id"]), None)
            if summary is None:
                raise ValueError("记录不存在")
            detail = history_payload([{
                "id": summary["id"], "created": summary["created"], "practice": data,
            }])[0]
            st.session_state.practice_details[(store.user_id, summary["id"])] = {"at": time.time(), "data": detail}
        elif operation == "collect":
            result["item_id"] = collect(store, command["practice_id"], command["turn_id"], command["form"])
        elif operation in ("save", "done", "pending", "remove", "undo"):
            result["version"] = update_mistake(
                store, command["id"], int(command["version"]), operation, command.get("note", ""),
            )
        else:
            raise ValueError("未知操作")
        if operation != "load_practice":
            st.session_state.pop("personal_cache", None)
        result["ok"] = True
    except Conflict:
        result.update(ok=False, error="记录已更新。请重新打开后再保存。")
    except (ValueError, LookupError, KeyError, TypeError):
        result.update(ok=False, error="保存未成功，请检查内容、能力选择和原句引用后重试。")
    except Exception as error:
        logging.warning("personal write failure %s", type(error).__name__)
        result.update(ok=False, error="暂时无法保存，输入仍然保留，请重试。")
    st.session_state[response_key] = result
    st.rerun()
