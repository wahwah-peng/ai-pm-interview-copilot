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
                  "gap": "需要核对入口", "probe_type": "verification",
                  "assessment_value": "判断候选人能否核实设备状态"}
        with patch.object(model, "request", return_value=output):
            self.assertEqual(model.follow(MATERIALS, focus, turns), output)
            output["source_id"] = "unknown"
            with self.assertRaises(ModelError):
                model.follow(MATERIALS, focus, turns)

    def test_review_keeps_valid_annotations_and_escapes_answer(self):
        answer = "<script> 无法确认。无法确认。"
        valid = {"kind": "优点", "quote": "<script>", "intent": "判断复现依据",
                 "strength": "说明了**原始输入**", "weakness": "缺少环境",
                 "fix": "记录环境", "reference": "我会记录触发条件。"}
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
        self.assertIn('for="review-question-1-quote-1"', rendered)
        self.assertIn('id="review-question-1-quote-1-panel"', rendered)
        answer_html, sidebar_html = rendered.split('<aside class="review-side"')
        self.assertNotIn("说明了原始输入", answer_html)
        self.assertIn("说明了<strong>原始输入</strong>", sidebar_html)
        self.assertIn("transform:translateX(100%)", rendered)
        self.assertIn("完整参考回答", answer_html)
        self.assertIn("局部参考答案", sidebar_html)
        self.assertIn("text-decoration-thickness:2px", rendered)
        self.assertIn("<u>&lt;script&gt;</u>", answer_html)
        self.assertIn('for="review-close-note" title="收起这条旁批"', answer_html)
        self.assertIn(':checked + label + .review-trigger-close {display:inline;}', rendered)
        self.assertIn("<strong>评价</strong>", answer_html)
        for title in ("推测的考察点", "优点", "缺点", "改进建议", "局部参考答案"):
            self.assertIn(f"<h4>{title}</h4>", sidebar_html)
        self.assertIn('id="review-close-note" aria-label="收起旁批" checked', rendered)
        self.assertIn("&lt;script&gt;", rendered)
        self.assertNotIn("<script>", rendered)
        del data["review"]["items"][0]["annotations"]
        self.assertIn("整体评价", review_html(data))

    def test_review_retries_incomplete_output_then_recovers_order(self):
        model = Model("https://example.invalid/v1", "unused", "test")
        turns = [{"id": str(i), "focus": 0, "depth": i, "answer": "原回答"} for i in range(2)]
        incomplete = [{"turn_id": turn["id"], "intent": "考察目的", "observation": "评价",
                       "suggestion": "改进"} for turn in reversed(turns)]
        note = {"kind": "缺口", "quote": "原回答", "intent": "考察判断依据",
                "strength": "交代了场景", "weakness": "缺少风险判断",
                "fix": "明确停止条件", "reference": "如果再次发生就停止放行。"}
        complete = [dict(item, reference="我会核对实际结果。", annotations=[note]) for item in incomplete]
        with patch.object(model, "request", side_effect=[
            {"priority": "任务", "items": incomplete}, {"priority": "任务", "items": complete},
        ]) as request:
            result = model.review(MATERIALS, [], turns)
        self.assertEqual(request.call_count, 2)
        self.assertEqual(result["review_revision"], "1.4")
        self.assertEqual([item["turn_id"] for item in result["items"]], ["0", "1"])
        self.assertTrue(all(item["annotations"] and item["reference"] for item in result["items"]))

    def test_photo_replay_filters_fact_collection_and_accepts_verification(self):
        model = Model("https://example.invalid/v1", "unused", "test")
        focus = {
            "objective": "判断信息不完整时如何推进异常定位",
            "decision_evidence": "能提出有区分度的下一步验证",
        }
        turns = [
            {"id": "main", "question": "怎样让研发复现？",
             "answer": "我会记录触发时间、助手原话和相册截图。"},
            {"id": "follow", "question": "是必现还是偶发？",
             "answer": "没有记录总测试次数和失败次数，所以不能确定是必现还是偶发。"},
        ]
        source = {"source_id": "follow", "quote": "没有记录总测试次数和失败次数",
                  "gap": "需要判断候选人如何验证出现频率"}
        checklist = dict(source, question="设备型号和系统版本分别是什么？", probe_type="fact")
        verification = dict(
            source, question="你会优先设计哪一步复测来区分必现和偶发？",
            probe_type="verification", assessment_value="判断是否能设计可重复的验证",
        )
        with patch.object(model, "request", side_effect=[checklist, verification, {"question": None}]):
            self.assertIsNone(model.follow(MATERIALS, focus, turns))
            self.assertEqual(model.follow(MATERIALS, focus, turns), verification)
            turns.append({"id": "retest", "question": verification["question"],
                          "answer": "固定设备与版本，按相同步骤多次复测并记录总次数和失败次数。"})
            self.assertIsNone(model.follow(MATERIALS, focus, turns))
