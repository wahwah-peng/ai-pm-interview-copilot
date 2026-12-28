import re
import unicodedata


# Frequent pairs add noise to short Chinese queries.
COMMON_PAIRS = set("公司 项目 用户 参与 负责 相关 实习 一个 以及 进行 需要 进行 情况 工作 能力".split())


def search_terms(text):
    normalized = unicodedata.normalize("NFKC", text).casefold()
    result = set(re.findall(r"[a-z][a-z0-9+#-]+", normalized))
    for phrase in re.findall(r"[\u3400-\u9fff]+", normalized):
        result.update(phrase[index:index + 2] for index in range(len(phrase) - 1))
    return result - COMMON_PAIRS


def retrieve(store, materials):
    jd = search_terms(materials["jd"])
    project = search_terms(materials["project"])
    candidates = store.ability_candidates(sorted(jd | project))
    ranked = []
    for card in candidates:
        terms = set(card["search_terms"])
        project_hits = len(terms & project)
        jd_hits = len(terms & jd)
        if project_hits < 2 or (jd_hits == 0 and project_hits < 4):
            continue
        score = 2 * project_hits + jd_hits
        snapshot = {key: card[key] for key in (
            "card_id", "version", "title", "objective", "question_pattern",
            "evidence_expected", "answer_outline", "followup_condition", "stop_condition",
        )}
        snapshot["sources"] = card["sources"]
        if card.get("capability"):
            snapshot["capability"] = card["capability"]
        if card.get("question_examples"):
            snapshot["question_examples"] = card["question_examples"]
        ranked.append((score, snapshot))
    ranked.sort(key=lambda item: (-item[0], item[1]["card_id"], -item[1]["version"]))
    return [card for _, card in ranked[:6]]
