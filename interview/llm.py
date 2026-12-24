import json
import logging
import re
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from . import prompts


class ModelError(Exception):
    pass


def required_text(data, key):
    value = data[key]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(key)
    return value.strip()


class Model:
    def __init__(self, base_url, api_key, model):
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.api_key = api_key
        self.model = model

    def request(self, instruction, payload):
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": prompts.BASE + "\n" + instruction},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
        }
        if (self.model == "kimi-k3.1-pro"
                and urlsplit(self.url).hostname in {"api.moonshot.cn", "api.moonshot.ai"}
                and instruction in {prompts.PLAN, prompts.FOLLOW}):
            body["reasoning_effort"] = "low"
        if (urlsplit(self.url).hostname in {"api.moonshot.cn", "api.moonshot.ai"}
                and self.model in {"kimi-k3.1-pro", "kimi-k3.1-pro-highspeed"}):
            body["reasoning_effort"] = "low"
        request = Request(
            self.url, json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
        )
        with urlopen(request, timeout=90) as response:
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
            except Exception as exc:
                logging.warning("model %s failure %s", kind, type(exc).__name__)
        raise ModelError(kind)

    def plan(self, materials):
        def validate(data):
            entries = data["focuses"]
            if not isinstance(entries, list) or not 1 <= len(entries) <= 2:
                raise ValueError("focuses")
            focuses = []
            for entry in entries:
                focus = {key: required_text(entry, key) for key in (
                    "title", "jd_evidence", "project_evidence", "question"
                )}
                if (focus["jd_evidence"] not in materials["jd"]
                        or focus["project_evidence"] not in materials["project"]):
                    raise ValueError("evidence")
                if any(old["question"] == focus["question"] for old in focuses):
                    raise ValueError("duplicate question")
                focuses.append(focus)
            return focuses

        return self.call("plan", prompts.PLAN, materials, validate, attempts=2)

    def follow(self, materials, focus, turns):
        def validate(data):
            if data["question"] is None:
                return None
            question = required_text(data, "question")
            if question in {turn["question"] for turn in turns}:
                raise ValueError("duplicate question")
            return question

        return self.call("follow", prompts.FOLLOW, {
            "materials": materials, "focus": focus, "turns": turns,
        }, validate)

    def review(self, materials, focuses, turns):
        def validate(data):
            items = data["items"]
            if not isinstance(items, list) or len(items) != len(turns):
                raise ValueError("items")
            feedback = []
            for item, turn in zip(items, turns):
                if item["turn_id"] != turn["id"]:
                    raise ValueError("turn_id")
                feedback.append({key: required_text(item, key) for key in (
                    "turn_id", "observation", "suggestion", "reference"
                )})
            return {"priority": required_text(data, "priority"), "items": feedback}

        return self.call("review", prompts.REVIEW, {
            "materials": materials, "focuses": focuses, "turns": turns,
        }, validate)
