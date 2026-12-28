import json
import logging
import re
import unicodedata
from difflib import SequenceMatcher
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from . import prompts


class ModelError(Exception):
    pass


def required_text(data, key):
    value = data.get(key) if isinstance(data, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(key)
    return value.strip()


DECISION_TYPES = {
    "priority": "需求或排查优先级",
    "tradeoff": "备选方案取舍",
    "attribution": "问题归因",
    "verification": "验证设计",
    "release": "验收或放行门槛",
    "boundary": "能力边界及兜底",
    "measurement": "指标定义和效果判读",
}


def normalized(text):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())


def similar(left, right):
    return bool(left and right) and SequenceMatcher(None, left, right, autojunk=False).ratio() >= 0.76


def decision_type(focus):
    kind = focus.get("decision_type")
    if kind in DECISION_TYPES:
        return kind
    # Older practices store an objective but no structured decision type.
    for field in ("objective", "question"):
        text = focus.get(field, "")
        for label, pattern in (
            ("release", "放行|验收|是否上线|能否发布|能否上线"),
            ("attribution", "归因|定位|区分.*失败"),
            ("verification", "对照|复测|验证"),
            ("priority", "优先|先查"),
            ("boundary", "能力边界|兜底|人工接管"),
            ("measurement", "指标|衡量"),
            ("tradeoff", "取舍|权衡|替代方案"),
        ):
            if re.search(pattern, text):
                return label
    return None


def duplicates_focus(new, old):
    if normalized(new["question"]) == normalized(old.get("question", "")):
        return True
    scene = normalized(new["project_evidence"])
    previous = normalized(old.get("project_evidence", ""))
    overlaps = min(len(scene), len(previous)) >= 6 and (scene in previous or previous in scene)
    if not (overlaps or similar(scene, previous)):
        return False
    kind = decision_type(new)
    return ((kind is not None and kind == decision_type(old))
            or similar(normalized(new["objective"]), normalized(old.get("objective", "")))
            or similar(normalized(new["question"]), normalized(old.get("question", ""))))


class Model:
    def __init__(self, base_url, api_key, model, retrieve_cards=None, retrieve_history=None):
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.api_key = api_key
        self.model = model
        self.retrieve_cards = retrieve_cards
        self.retrieve_history = retrieve_history

    def request(self, instruction, payload):
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": prompts.BASE + "\n" + instruction},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
        }
        if (urlsplit(self.url).hostname in {"api.moonshot.cn", "api.moonshot.ai"}
                and self.model in {"kimi-k3.1-pro", "kimi-k3.1-pro-highspeed"}):
            body["reasoning_effort"] = "low"
        request = Request(
            self.url, json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
        )
        timeout = 150 if instruction == prompts.REVIEW else 90
        with urlopen(request, timeout=timeout) as response:
            content = json.load(response)["choices"][0]["message"]["content"]
        fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", content.strip(), re.S)
        return json.loads(fenced[1] if fenced else content)

    def call(self, kind, instruction, payload, validate, attempts=1):
        for _ in range(attempts):
            try:
                result = validate(self.request(instruction, payload))
                logging.info("model %s success", kind)
                return result
            except TimeoutError:
                logging.warning("model %s failure TimeoutError", kind)
                break
            except HTTPError as exc:
                logging.warning("model %s failure HTTP %s", kind, exc.code)
                exc.close()
            except json.JSONDecodeError:
                logging.warning("model %s failure invalid_json", kind)
            except ValueError as exc:
                fields = {"items", "turn_id", "intent", "observation", "suggestion", "reference", "priority", "annotations", "card_ids", "answer_points", "point", "duplicate_focus", "decision_type", "standard_ids"}
                category = exc.args[0] if exc.args and isinstance(exc.args[0], str) and exc.args[0] in fields else "invalid_output"
                logging.warning("model %s failure validation %s", kind, category)
            except Exception as exc:
                logging.warning("model %s failure %s", kind, type(exc).__name__)
        raise ModelError(kind)

    def plan(self, materials):
        candidates = self.retrieve_cards(materials) if self.retrieve_cards else []
        by_id = {card["card_id"]: card for card in candidates}
        standards = {
            example["standard"]["ref"]: example["standard"]
            for card in candidates for example in card.get("question_examples", [])
            if example.get("standard")
        }
        history = self.retrieve_history(materials) if self.retrieve_history else []
        payload = {**materials, "knowledge_candidates": candidates,
                   "recent_focuses": history, "decision_types": DECISION_TYPES}

        def validate(data):
            entries = data["focuses"]
            if not isinstance(entries, list) or not 1 <= len(entries) <= 2:
                raise ValueError("focuses")
            focuses = []
            for entry in entries:
                focus = {key: required_text(entry, key) for key in (
                    "title", "jd_evidence", "project_evidence", "objective", "decision_evidence", "question"
                )}
                if (focus["jd_evidence"] not in materials["jd"]
                        or focus["project_evidence"] not in materials["project"]):
                    raise ValueError("evidence")
                if self.retrieve_history:
                    kind = required_text(entry, "decision_type")
                    if kind not in DECISION_TYPES:
                        raise ValueError("decision_type")
                    focus["decision_type"] = kind
                if any(duplicates_focus(focus, old) for old in (*history, *focuses)):
                    payload["rejected_focus"] = focus
                    raise ValueError("duplicate_focus")
                selected = entry.get("card_ids", [])
                if (not isinstance(selected, list) or len(selected) > 2
                        or any(not isinstance(key, str) or key not in by_id for key in selected)
                        or len(set(selected)) != len(selected)):
                    raise ValueError("card_ids")
                if self.retrieve_cards:
                    selected_standards = entry.get("standard_ids", [])
                    if (not isinstance(selected_standards, list)
                            or len(selected_standards) > 2
                            or any(not isinstance(ref, str) or ref not in standards
                                   for ref in selected_standards)
                            or len(set(selected_standards)) != len(selected_standards)):
                        raise ValueError("standard_ids")
                    allowed_refs = {
                        example["standard"]["ref"]
                        for key in selected for example in by_id[key].get("question_examples", [])
                        if example.get("standard")
                    }
                    if (set(selected_standards) - allowed_refs
                            or (allowed_refs and not selected_standards)):
                        raise ValueError("standard_ids")
                    focus["standards"] = [standards[ref] for ref in selected_standards]
                    types = {standard["question_type"] for standard in focus["standards"]}
                    if len(types) > 1:
                        raise ValueError("standard_ids")
                    if types:
                        focus["question_type"] = types.pop()
                    focus["standard_status"] = "matched" if selected_standards else "no_relevant_standard"
                    focus["knowledge"] = [by_id[key] for key in selected]
                    focus["retrieval"] = {
                        "status": "used" if selected else "no_relevant_match",
                        "candidates": [{key: card[key] for key in ("card_id", "version")} for card in candidates],
                    }
                focuses.append(focus)
            return focuses

        return self.call("plan", prompts.PLAN, payload, validate, attempts=2)

    def follow(self, materials, focus, turns):
        def validate(data):
            if data["question"] is None:
                return None
            question = required_text(data, "question")
            if question in {turn["question"] for turn in turns}:
                raise ValueError("duplicate question")
            source_id = required_text(data, "source_id")
            quote = required_text(data, "quote")
            answer = next((turn["answer"] for turn in turns if turn["id"] == source_id), "")
            if quote not in answer:
                raise ValueError("followup quote")
            if data.get("probe_type") not in ("criterion", "tradeoff", "verification"):
                return None
            return {"question": question, "source_id": source_id, "quote": quote,
                    "gap": required_text(data, "gap"), "probe_type": data["probe_type"],
                    "assessment_value": required_text(data, "assessment_value")}

        return self.call("follow", prompts.FOLLOW, {
            "materials": materials, "focus": focus, "turns": turns,
        }, validate)

    def review(self, materials, focuses, turns):
        def validate(data):
            items = data.get("items") if isinstance(data, dict) else None
            if not isinstance(items, list) or len(items) != len(turns):
                raise ValueError("items")
            by_id = {}
            for item in items:
                turn_id = required_text(item, "turn_id")
                if turn_id in by_id:
                    raise ValueError("turn_id")
                by_id[turn_id] = item
            feedback = []
            for turn in turns:
                item = by_id.get(turn["id"])
                if item is None:
                    raise ValueError("turn_id")
                entry = {key: required_text(item, key) for key in (
                    "turn_id", "intent", "observation", "suggestion", "reference"
                )}
                later = turns[len(feedback) + 1:]
                related = item.get("related_turn_id")
                entry["related_turn_id"] = related if not turn["depth"] and any(
                    other["id"] == related and other["focus"] == turn["focus"] and other["depth"]
                    for other in later
                ) else None
                entry["annotations"] = validated_annotations(item.get("annotations"), turn["answer"])
                if not entry["annotations"]:
                    raise ValueError("annotations")
                if self.retrieve_cards:
                    points = item.get("answer_points")
                    if not isinstance(points, list) or not 1 <= len(points) <= 3:
                        raise ValueError("answer_points")
                    entry["answer_points"] = [required_text({"point": point}, "point") for point in points]
                feedback.append(entry)
            return {"schema_version": 1, "review_revision": "2.0" if self.retrieve_cards else "1.4",
                    "priority": required_text(data, "priority"), "items": feedback}

        return self.call("review", prompts.REVIEW, {
            "materials": materials, "focuses": focuses, "turns": turns,
        }, validate, attempts=2)


def validated_annotations(items, answer):
    if not isinstance(items, list):
        return []
    annotations = []
    for item in items:
        try:
            kind, quote = (required_text(item, key) for key in ("kind", "quote"))
            details = {key: required_text(item, key) for key in (
                "intent", "strength", "weakness", "fix", "reference"
            )}
            offset = answer.find(quote)
            if (kind not in {"优点", "缺口", "表述不清"}
                    or offset < 0 or answer.find(quote, offset + 1) >= 0):
                continue
            annotations.append(dict(kind=kind, quote=quote, offset=offset, **details))
        except (TypeError, KeyError, ValueError):
            continue
    accepted = []
    end = 0
    for item in sorted(annotations, key=lambda item: item["offset"]):
        if item["offset"] >= end:
            accepted.append(item)
            end = item["offset"] + len(item["quote"])
    return accepted[:3]
