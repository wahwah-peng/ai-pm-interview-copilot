import json
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from interview.abilities import framework_from_catalog, suggest_ability
from interview.demo import DemoModel, MATERIALS
from interview.llm import Model, ModelError
from interview.personal import validate_collection
from interview.question_bank import standard_snapshot


def seed_data():
    sql = (Path(__file__).parents[1] / "migrations/008_v5_capability_standards.sql").read_text()
    framework = json.loads(sql.split("VALUES (2, 'published', '", 1)[1].split("'::jsonb)", 1)[0].replace("''", "'"))
    entries = sql.split("INSERT INTO v5_standards_seed VALUES\n", 1)[1].split(";\n", 1)[0]
    standards = [json.loads(line.strip().removeprefix("('").removesuffix(",").removesuffix("'::jsonb)").
                           replace("''", "'")) for line in entries.splitlines()]
    return framework, standards


class StandardsTests(TestCase):
    def setUp(self):
        self.catalog, self.standards = seed_data()

    def test_all_source_questions_have_versioned_evidence_and_valid_classification(self):
        github = [s for s in self.standards if not s["question_id"].startswith("V3-")]
        self.assertEqual(len(github), 133)
        self.assertEqual(len({s["question_id"] for s in github}), 133)
        definitions = {a["id"]: a for a in self.catalog["abilities"]}
        self.assertEqual(len(definitions), 23)
        for item in self.standards:
            self.assertIn(item["primary_ability"], definitions)
            self.assertTrue(set(item["secondary_abilities"]) <= definitions.keys())
            self.assertNotIn(item["primary_ability"], item["secondary_abilities"])
            self.assertIn(len(item["points"]), (2, 3, 4))
            self.assertTrue(all(point["description"] and point["evidence"] and point["required"]
                                for point in item["points"]))
            self.assertEqual(len({p["id"] for p in item["points"]}), len(item["points"]))
            self.assertTrue(item["accepted_alternatives"])
            self.assertTrue(item["reference_type"])

    def test_duplicate_keeps_original_id_and_resolves_to_published_canonical_question(self):
        retired = [s for s in self.standards if s["status"] == "retired"]
        self.assertEqual(len(retired), 1)
        canonical = next(s for s in self.standards if s["question_id"] == retired[0]["duplicate_of"])
        self.assertEqual(canonical["status"], "published")
        self.assertNotEqual(canonical["question_id"], retired[0]["question_id"])

    def test_corrections_use_question_evidence_instead_of_legacy_card_label(self):
        by_id = {s["question_id"]: s for s in self.standards}
        expected = {
            "GH-Q-0005": ("collaboration", "experience"),
            "GH-Q-0008": ("evaluation", "hypothetical"),
            "GH-Q-0017": ("attribution", "hypothetical"),
            "GH-Q-0025": ("prompt", "experience"),
            "GH-Q-0043": ("role_fit", "experience"),
            "WIKI-EXP-douyin-ai-pm-202602-61": ("basics", "knowledge"),
        }
        for id, (ability, kind) in expected.items():
            self.assertEqual((by_id[id]["primary_ability"], by_id[id]["question_type"]), (ability, kind))

    def test_snapshot_is_detached_and_preserves_definitions_after_catalog_changes(self):
        original = next(s for s in self.standards if s["question_id"] == "GH-Q-0025")
        snapshot = standard_snapshot(original, self.catalog)
        before = deepcopy(snapshot)
        original["points"][0]["evidence"] = "edited later"
        self.catalog["abilities"][0]["name"] = "edited later"
        self.assertEqual(snapshot, before)
        self.assertEqual(suggest_ability({"standards": [snapshot], "knowledge": [{"card_id": "K07"}]}),
                         ("ai", "prompt"))

    def test_legacy_and_new_mistake_snapshots_retain_their_own_framework_versions(self):
        form = dict(dimension_id="ai", ability_id="agent", problem="缺乏工具执行证据",
                    improvement="补可核查结果", quote="查结果")
        old = validate_collection(form, "我会查结果")
        new = validate_collection(form, "我会查结果", self.catalog)
        self.assertEqual(old["framework_version"], 1)
        self.assertEqual(old["ability"], "Agent 与 RAG 产品设计")
        self.assertEqual(new["framework_version"], 2)
        self.assertEqual(new["ability"], "Agent 产品设计")
        self.assertIn("rag", framework_from_catalog(self.catalog)["ai"][1])

    def test_plan_uses_only_supplied_standard_and_passes_same_snapshot_to_follow_and_review(self):
        standard = standard_snapshot(self.standards[7], self.catalog)
        card = dict(card_id="K09", version=1, title="评测覆盖",
                    question_examples=[{"standard": standard}], sources=[])
        output = deepcopy(DemoModel().plan(MATERIALS)[0])
        output.update(card_ids=["K09"], standard_ids=[standard["ref"]])
        model = Model("https://example.invalid/v1", "unused", "test", retrieve_cards=lambda _: [card])
        with patch.object(model, "request", return_value={"focuses": [output]}):
            focus = model.plan(MATERIALS)[0]
        self.assertEqual(focus["standards"], [standard])
        self.assertEqual(focus["standard_status"], "matched")
        turns = [{"id": "turn", "depth": 0, "focus": 0, "answer": "我会核对", "question": "如何评测？"}]
        with patch.object(model, "request", return_value={"question": None}) as request:
            model.follow(MATERIALS, focus, turns)
            self.assertEqual(request.call_args.args[1]["focus"]["standards"], [standard])
        review = DemoModel().review(MATERIALS, [focus], turns)
        for item in review["items"]:
            item["answer_points"] = ["核对证据"]
        with patch.object(model, "request", return_value=review) as request:
            model.review(MATERIALS, [focus], turns)
            self.assertEqual(request.call_args.args[1]["focuses"][0]["standards"], [standard])
        with patch.object(model, "request", return_value={"focuses": [dict(output, standard_ids=["invented"])]}):
            with self.assertRaises(ModelError):
                model.plan(MATERIALS)

    def test_unmatched_materials_can_generate_without_mislabeling_a_standard(self):
        model = Model("https://example.invalid/v1", "unused", "test", retrieve_cards=lambda _: [])
        output = deepcopy(DemoModel().plan(MATERIALS)[0])
        output.update(card_ids=[], standard_ids=[])
        with patch.object(model, "request", return_value={"focuses": [output]}):
            focus = model.plan(MATERIALS)[0]
        self.assertEqual(focus["standards"], [])
        self.assertEqual(focus["standard_status"], "no_relevant_standard")
