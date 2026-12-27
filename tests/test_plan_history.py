from contextlib import nullcontext
from unittest import TestCase
from unittest.mock import Mock, patch

from interview.llm import Model
from interview.storage import Memory, Postgres
from interview.workflow import Workflow


class PlanHistoryTests(TestCase):
    def test_three_rounds_with_identical_materials_reject_rephrased_focuses(self):
        materials = {
            "project": "我对比提示词并核对实际保存结果。我为语音拍照异常设计复测。",
            "jd": "负责 AI 产品评测与异常验收。",
            "company": "",
        }
        first = {
            "title": "上线判断", "jd_evidence": "AI 产品评测",
            "project_evidence": "我对比提示词并核对实际保存结果",
            "objective": "依据风险判断能否放行", "decision_evidence": "工具与状态一致性",
            "decision_type": "release", "question": "新版表现好但错误承诺仍存在，你会放行吗？",
        }
        second = dict(first, project_evidence="我为语音拍照异常设计复测",
                      objective="设计最小复测", decision_evidence="对照组与通过门槛",
                      decision_type="verification", question="怎样设计最小复测来确认照片确实保存？")
        third = dict(first, objective="拆分故障归因", decision_evidence="工具执行与状态反馈的分界",
                     decision_type="attribution", question="你会用什么证据区分执行失败和状态回传失败？")
        paraphrase = dict(first, question="错误承诺还出现时，你会允许新提示词上线吗？")
        store = Memory()
        history_store = Postgres("unused", user_id="test-owner")
        connection = Mock()

        def query(sql, params):
            self.assertIn("owner_id = %s", sql)
            self.assertEqual(params, ("test-owner",))
            return Mock(fetchall=lambda: [
                (record["focuses"], record["turns"])
                for _, record in reversed(list(store.records.values())) if record["turns"]
            ])

        connection.execute.side_effect = query
        history_store.connect = lambda: nullcontext(connection)
        model = Model("https://example.invalid/v1", "unused", "test",
                      retrieve_history=history_store.recent_focuses)
        workflow = Workflow(store, model)
        outputs = iter([first, paraphrase, second, second, third])
        histories = []

        def respond(instruction, payload):
            histories.append((len(payload["recent_focuses"]), payload.get("rejected_focus")))
            return {"focuses": [next(outputs)]}

        with patch.object(model, "request", side_effect=respond):
            for index, expected in enumerate((first, second, third)):
                workflow.create(str(index), materials)
                workflow.advance(str(index))
                self.assertEqual(store.load(str(index))[1]["focuses"], [expected])

        self.assertEqual([count for count, _ in histories], [0, 1, 1, 2, 2])
        self.assertEqual(histories[2][1], paraphrase)
        self.assertEqual(histories[4][1], second)

    def test_history_returns_only_shown_focuses_supported_by_current_project(self):
        visible = {"project_evidence": "核对工具结果", "question": "如何核对？"}
        unseen = {"project_evidence": "设计复测", "question": "如何复测？"}
        unrelated = {"project_evidence": "另一个项目", "question": "如何取舍？"}
        store = Postgres("unused", user_id="test-owner")
        connection = Mock()
        connection.execute.return_value.fetchall.return_value = [
            ([visible, unseen], [{"depth": 0, "focus": 0}, {"depth": 1, "focus": 0}]),
            ([unrelated], [{"depth": 0, "focus": 0}]),
        ]
        with patch.object(store, "connect", return_value=nullcontext(connection)):
            self.assertEqual(store.recent_focuses({"project": "核对工具结果，设计复测"}), [visible])
