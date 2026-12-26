MATERIALS = {
    "project": "在魔镜项目中参与 Agent 结果一致性评测。发现保存工具返回失败，但 Agent 回复已经保存。核对了 Agent 回复、工具结果和实际保存状态，并对两版提示词做了对照验证。",
    "jd": "协助进行 AIGC 工具测试与对比反馈，记录典型问题及复现条件，为产品迭代提供依据。",
    "company": "",
}


class DemoModel:
    def plan(self, materials):
        return [{
            "title": "评测执行与问题发现",
            "objective": "核对工具结果与实际状态",
            "decision_evidence": "用实际状态解释异常判定",
            "jd_evidence": "AIGC 工具测试与对比反馈",
            "project_evidence": "保存工具返回失败，但 Agent 回复已经保存",
            "question": "选一次 Agent 评测异常，你如何确认实际结果？",
        }, {
            "title": "验证方法与反馈",
            "objective": "说明判断版本差异的依据",
            "decision_evidence": "解释风险与收益如何影响版本选择",
            "jd_evidence": "记录典型问题及复现条件",
            "project_evidence": "对两版提示词做了对照验证",
            "question": "一次提示词对照中，你凭什么判断两版表现有差异？",
        }]

    def follow(self, materials, focus, turns):
        questions = {
            "评测执行与问题发现": (
                "你按什么顺序核对回复、工具返回与实际保存状态？",
                "如果再次遇到这种不一致，你会记录哪些复现条件？",
            ),
            "验证方法与反馈": (
                "对照验证中，你固定了哪些条件？",
                "你会依据哪些观测结果决定是否采用新版提示词？",
            ),
        }
        turn = turns[-1]
        return {
            "question": questions[focus["title"]][turn["depth"]],
            "source_id": turn["id"], "quote": turn["answer"][:30],
            "gap": "核对与判断的具体依据",
        }

    def review(self, materials, focuses, turns):
        return {
            "schema_version": 1,
            "priority": "练习在 60 秒内讲清一次异常发现，按现象、核查动作和确认结果组织回答。",
            "items": [{
                "turn_id": turn["id"],
                "intent": focuses[turn["focus"]]["objective"],
                "annotations": [{
                    "kind": "表述不清", "quote": turn["answer"][:30], "offset": 0,
                    "intent": "考察能否用实际证据支撑判断。",
                    "strength": "给出了一个**可以继续核对的线索**。",
                    "weakness": "演示批注。核对入口和观察结果需要明确。",
                    "reference": "我按当时的核对步骤确认结果。待补：实际入口与观察。",
                    "fix": "补充实际核对入口与观察结果。",
                }],
                "observation": "演示反馈。检查这道回答是否交代了你亲自核对的证据。",
                "suggestion": "按实际操作顺序说明证据来源，并补充已确认的结果。",
                "reference": turn["answer"] + "\n\n待补：可核实的结果或复现条件（如有）。",
            } for turn in turns],
        }
