from unittest import TestCase
from unittest.mock import patch

from interview.demo import DemoModel, MATERIALS
from interview.llm import Model, ModelError, validated_annotations
from interview.review_ui import review_html


class EvidenceTests(TestCase):
    def test_followup_requires_quote_from_the_named_answer(self):
        model = Model("https://example.invalid/v1", "unused", "test")
        focus = DemoModel().plan(MATERIALS)[0]
        turns = [{"id": "first", "question": "发生了什么？", "answer": "我检查了设备。"}]
        output = {"question": "从哪里检查？", "source_id": "first", "quote": "检查了设备",
                  "gap": "需要核对入口"}
        with patch.object(model, "request", return_value=output):
            self.assertEqual(model.follow(MATERIALS, focus, turns), output)
            output["source_id"] = "unknown"
            with self.assertRaises(ModelError):
                model.follow(MATERIALS, focus, turns)

    def test_review_keeps_valid_annotations_and_escapes_answer(self):
        answer = "<script> 无法确认。无法确认。"
        valid = {"kind": "优点", "quote": "<script>", "analysis": "说明了原始输入"}
        ambiguous = dict(valid, quote="无法确认")
        fabricated = dict(valid, quote="未说过")
        annotations = validated_annotations([ambiguous, fabricated, valid], answer)
        self.assertEqual(len(annotations), 1)
        self.assertEqual(annotations[0]["offset"], 0)
        data = {
            "focuses": [{"title": "测试"}],
            "turns": [{"id": "first", "focus": 0, "depth": 0, "question": "什么？", "answer": answer}],
            "review": {"items": [{"turn_id": "first", "annotations": annotations,
                                 "observation": "评价", "suggestion": "方向", "reference": "待补"}]},
        }
        rendered = review_html(data)
        self.assertIn('href="#review-question-1-quote-1"', rendered)
        self.assertIn("&lt;script&gt;", rendered)
        self.assertNotIn("<script>", rendered)
        del data["review"]["items"][0]["annotations"]
        self.assertIn("整体评价", review_html(data))

    def test_review_recovers_order_and_accepts_missing_optional_feedback(self):
        model = Model("https://example.invalid/v1", "unused", "test")
        turns = [{"id": str(i), "focus": 0, "depth": i, "answer": "原回答"} for i in range(2)]
        items = [{"turn_id": turn["id"], "intent": "考察目的", "observation": "评价",
                  "suggestion": "改进"} for turn in reversed(turns)]
        items[0]["annotations"] = "格式不正确"
        with patch.object(model, "request", return_value={"priority": "任务", "items": items}):
            items = model.review(MATERIALS, [], turns)["items"]
        self.assertEqual([item["turn_id"] for item in items], ["0", "1"])
        self.assertEqual([item["annotations"] for item in items], [[], []])
