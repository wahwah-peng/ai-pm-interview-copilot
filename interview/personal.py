from copy import deepcopy

from .abilities import framework_from_catalog, ability_snapshot, suggest_ability
from .storage import Conflict


def collection_draft(practice, turn):
    focus = practice["focuses"][turn["focus"]]
    review = next((item for item in practice.get("review", {}).get("items", [])
                   if item["turn_id"] == turn["id"]), {})
    dimension, ability = suggest_ability(focus)
    annotation = next((item for item in review.get("annotations", []) if item.get("weakness")), {})
    return {
        "dimension_id": dimension, "ability_id": ability,
        "problem": annotation.get("weakness") or review.get("observation", ""),
        "improvement": annotation.get("fix") or review.get("suggestion", ""),
        "quote": annotation.get("quote") or review.get("evidence", ""), "note": "",
    }


def validate_collection(form, answer, catalog=None):
    if not isinstance(form, dict):
        raise ValueError("收录格式不正确")
    dimension, ability = form.get("dimension_id"), form.get("ability_id")
    framework = framework_from_catalog(catalog)
    if dimension not in framework or ability not in framework[dimension][1]:
        raise ValueError("请选择有效的能力")
    result = ability_snapshot(dimension, ability, catalog)
    for name in ("problem", "improvement", "quote", "note"):
        value = form.get(name, "")
        if not isinstance(value, str) or len(value) > 12000:
            raise ValueError("输入内容过长或格式不正确")
        result[name] = value.strip()
    if not result["problem"] or not result["improvement"]:
        raise ValueError("请填写本次主要问题和改进建议")
    if result["quote"] and result["quote"] not in answer:
        raise ValueError("引用需要逐字来自本次原回答，也可以留空并手动说明问题")
    return result


def load_personal(store, page):
    with store.connect() as conn:
        if page == "history":
            rows = conn.execute(
                """SELECT id, created_at, data->'materials'->>'project', data->>'phase',
                    (SELECT count(*) FROM jsonb_array_elements(coalesce(data->'turns','[]'::jsonb)) t
                     WHERE coalesce(t->>'answer','') <> '')
                FROM public.interview_practices WHERE owner_id=%s ORDER BY created_at DESC, id""",
                (store.user_id,),
            ).fetchall()
            markers = conn.execute(
                """SELECT id, practice_id, turn_id FROM public.interview_mistakes
                WHERE owner_id=%s AND removed_at IS NULL""", (store.user_id,),
            ).fetchall()
            return (
                [{"id": str(id), "created": created.isoformat(), "title": (project or "项目练习").splitlines()[0][:90],
                  "phase": phase, "answer_count": count} for id, created, project, phase, count in rows],
                [{"id": str(id), "practice_id": str(practice_id), "turn_id": turn_id}
                 for id, practice_id, turn_id in markers],
            )
        rows = conn.execute(
            """SELECT id, practice_id, turn_id, version, status, created_at, updated_at, data
            FROM public.interview_mistakes WHERE owner_id=%s AND removed_at IS NULL
            ORDER BY created_at DESC, id""", (store.user_id,),
        ).fetchall()
    return [], [
        {"id": str(id), "practice_id": str(practice_id), "turn_id": turn_id,
         "version": version, "status": status, "created": created.isoformat(),
         "updated": updated.isoformat(), "data": data}
        for id, practice_id, turn_id, version, status, created, updated, data in rows
    ]


def collect(store, practice_id, turn_id, form):
    from psycopg.types.json import Jsonb

    # The source and all snapshots are read on the server under the current owner.
    _, practice = store.load(practice_id)
    if practice.get("phase") != "complete" or not practice.get("review"):
        raise ValueError("请从已完成复盘收录")
    turn = next((turn for turn in practice["turns"] if turn["id"] == turn_id and turn["answer"]), None)
    if turn is None:
        raise ValueError("问答不存在")
    catalog = store.load_catalog()
    confirmed = validate_collection(form, turn["answer"], catalog)
    draft = collection_draft(practice, turn)
    feedback = next((item for item in practice["review"]["items"] if item["turn_id"] == turn_id), None)
    if feedback is None:
        raise ValueError("该题缺少复盘")
    data = dict(confirmed, draft=draft, question=turn["question"], answer=turn["answer"],
                focus=deepcopy(practice["focuses"][turn["focus"]]), feedback=deepcopy(feedback),
                question_bank_id=turn.get("question_bank_id"),
                question_bank_version=turn.get("question_bank_version"),
                source_type=practice.get("record_source", "practice"))
    with store.connect() as conn:
        row = conn.execute(
            """INSERT INTO public.interview_mistakes(owner_id, practice_id, turn_id, data)
            VALUES (%s,%s,%s,%s)
            ON CONFLICT(owner_id, practice_id, turn_id) DO UPDATE
            SET removed_at = NULL, updated_at = now(),
                version = interview_mistakes.version + 1,
                data = EXCLUDED.data, status = 'pending'
            WHERE interview_mistakes.removed_at IS NOT NULL
            RETURNING id""", (store.user_id, practice_id, turn_id, Jsonb(data)),
        ).fetchone()
        if row:
            return str(row[0])
        return str(conn.execute(
            """SELECT id FROM public.interview_mistakes
            WHERE owner_id=%s AND practice_id=%s AND turn_id=%s""",
            (store.user_id, practice_id, turn_id),
        ).fetchone()[0])


def update_mistake(store, item_id, version, operation, note=""):
    if operation not in ("save", "done", "pending", "remove", "undo"):
        raise ValueError("未知操作")
    if not isinstance(note, str) or len(note) > 12000:
        raise ValueError("笔记过长")
    with store.connect() as conn:
        row = conn.execute(
            """UPDATE public.interview_mistakes
            SET data = CASE WHEN %s IN ('save','done','pending')
                         THEN jsonb_set(data, '{note}', to_jsonb(%s::text)) ELSE data END,
                status = CASE WHEN %s IN ('done','pending') THEN %s ELSE status END,
                removed_at = CASE WHEN %s = 'remove' THEN now()
                                  WHEN %s = 'undo' THEN NULL ELSE removed_at END,
                updated_at = now(), version = version + 1
            WHERE id=%s AND owner_id=%s AND version=%s
              AND ((%s = 'undo' AND removed_at IS NOT NULL)
                   OR (%s <> 'undo' AND removed_at IS NULL))
            RETURNING version""",
            (operation, note, operation, operation, operation, operation,
             item_id, store.user_id, version, operation, operation),
        ).fetchone()
        if row is None:
            raise Conflict()
        return row[0]
