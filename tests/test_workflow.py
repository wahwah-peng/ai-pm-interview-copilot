from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from interview.demo import DemoModel, MATERIALS
from interview.llm import Model, ModelError
from interview.storage import Conflict, Memory
from interview.workflow import Workflow


class WorkflowTests(TestCase):
    def setUp(self):
        self.store = Memory()
        self.model = DemoModel()
        self.workflow = Workflow(self.store, self.model)
        self.id = str(uuid4())
        self.workflow.create(self.id, MATERIALS)

    def state(self):
        return self.store.load(self.id)[1]

    def answer(self, answer="我核对了工具返回和实际保存状态。"):
        turn = self.state()["turns"][-1]
        self.workflow.submit(self.id, turn["id"], answer)
        return turn["id"]

    def test_complete_both_focuses_and_enforce_followup_limit(self):
        self.workflow.advance(self.id)
        for _ in range(6):
            self.answer()
        state = self.state()
        self.assertEqual(state["phase"], "complete")
        self.assertEqual([(t["focus"], t["depth"]) for t in state["turns"]],
                         [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2)])
        self.assertEqual(len(state["review"]["items"]), 6)

    def test_clear_answers_skip_followups(self):
        self.workflow.advance(self.id)
        with patch.object(self.model, "follow", return_value=None):
            self.answer()
            self.assertEqual(self.state()["turns"][-1]["focus"], 1)
            self.answer()
        self.assertEqual(self.state()["phase"], "complete")
        self.assertEqual(len(self.state()["review"]["items"]), 2)

    def test_early_review_excludes_unanswered_and_future_focuses(self):
        self.workflow.advance(self.id)
        turn_id = self.answer()
        with patch.object(self.model, "review", wraps=self.model.review) as review:
            self.workflow.finish(self.id)
        self.assertEqual(len(review.call_args.args[1]), 1)
        self.assertEqual([item["turn_id"] for item in self.state()["review"]["items"]], [turn_id])

    def test_answer_survives_model_error_and_duplicate_submission(self):
        self.workflow.advance(self.id)
        turn_id = self.state()["turns"][0]["id"]
        with patch.object(self.model, "follow", side_effect=ModelError):
            with self.assertRaises(ModelError):
                self.answer()
        self.workflow.submit(self.id, turn_id, "重复内容")
        self.assertEqual(self.state()["phase"], "next")
        self.assertEqual(self.state()["turns"][0]["answer"], "我核对了工具返回和实际保存状态。")
        self.workflow.advance(self.id)
        self.workflow.advance(self.id)
        self.assertEqual(len(self.state()["turns"]), 2)

    def test_retry_failed_plan_and_review(self):
        with patch.object(self.model, "plan", side_effect=ModelError):
            with self.assertRaises(ModelError):
                self.workflow.advance(self.id)
        self.assertEqual(self.state()["materials"], MATERIALS)
        self.workflow.advance(self.id)
        self.answer()
        with patch.object(self.model, "review", side_effect=ModelError):
            with self.assertRaises(ModelError):
                self.workflow.finish(self.id)
        self.assertEqual(self.state()["phase"], "review")
        self.workflow.advance(self.id)
        self.assertEqual(self.state()["phase"], "complete")

    def test_blank_answer_and_stale_save(self):
        self.workflow.advance(self.id)
        version, snapshot = self.store.load(self.id)
        with self.assertRaises(ValueError):
            self.answer("   ")
        self.workflow.finish(self.id)
        self.assertEqual(self.state()["phase"], "answer")
        self.answer()
        with self.assertRaises(Conflict):
            self.store.save(self.id, version, snapshot)


class ModelContractTests(TestCase):
    def test_plan_retries_invalid_evidence(self):
        model = Model("https://example.invalid/v1", "unused", "demo")
        focuses = DemoModel().plan(MATERIALS)
        invalid = dict(focuses[0], jd_evidence="未出现在 JD 的要求")
        with patch.object(model, "request", side_effect=[{"focuses": [invalid]}, {"focuses": focuses}]) as request:
            self.assertEqual(model.plan(MATERIALS), focuses)
        self.assertEqual(request.call_count, 2)

    def test_review_rejects_wrong_id_and_empty_followup(self):
        model = Model("https://example.invalid/v1", "unused", "demo")
        with patch.object(model, "request", return_value={"priority": "练习", "items": [{"turn_id": "wrong"}]}):
            with self.assertRaises(ModelError):
                model.review(MATERIALS, [], [{"id": "expected"}])
        with patch.object(model, "request", return_value={"question": "  "}):
            with self.assertRaises(ModelError):
                model.follow(MATERIALS, {}, [])
