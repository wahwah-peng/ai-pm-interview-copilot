FRAMEWORK_VERSION = 1

FRAMEWORK = {
    "logic": ("逻辑与结构化表达", {
        "decomposition": "结构化拆解", "expression": "有层次地组织表达",
    }),
    "product": ("通用产品能力", {
        "insight": "用户洞察与同理心", "requirements": "需求分析与优先级",
        "design": "方案设计", "collaboration": "跨角色沟通与推进",
    }),
    "experiment": ("数据与实验能力", {
        "metrics": "指标定义与数据解读", "experiments": "实验设计与验收判断", "attribution": "证据归因",
    }),
    "ai": ("AI 专项能力", {
        "basics": "AI 基础概念", "boundary": "AI 能力边界与风险判断",
        "evaluation": "效果评估体系", "agent": "Agent 与 RAG 产品设计",
    }),
    "business": ("业务与落地能力", {
        "goals": "业务目标判断", "cost": "成本收益取舍", "release": "上线风险控制",
    }),
}

# Each retrieval card belongs to a concrete ability in the shared framework.
CARD_MAPPING = {
    "K01": ("logic", "expression"),
    "K02": ("product", "design"),
    "K03": ("product", "requirements"),
    "K04": ("ai", "boundary"),
    "K05": ("experiment", "metrics"),
    "K06": ("ai", "evaluation"),
    "K07": ("experiment", "experiments"),
    "K08": ("business", "release"),
    "K09": ("ai", "evaluation"),
    "K10": ("ai", "evaluation"),
    "K11": ("ai", "agent"),
    "K12": ("ai", "boundary"),
    "K13": ("experiment", "attribution"),
    "K14": ("experiment", "attribution"),
    "K15": ("experiment", "experiments"),
    "K16": ("business", "release"),
    "K17": ("ai", "boundary"),
    "K18": ("ai", "boundary"),
    "K19": ("ai", "agent"),
    "K20": ("ai", "agent"),
    "K21": ("ai", "boundary"),
    "K22": ("business", "cost"),
}

def framework_from_catalog(catalog):
    if not catalog:
        return FRAMEWORK
    return {
        item["id"]: (item["name"], {
            ability["id"]: ability["name"] for ability in catalog["abilities"]
            if ability["dimension_id"] == item["id"]
        }) for item in catalog["dimensions"]
    }


def ability_snapshot(dimension, ability, catalog=None):
    dimension_name, abilities = framework_from_catalog(catalog)[dimension]
    return {"dimension_id": dimension, "dimension": dimension_name,
            "ability_id": ability, "ability": abilities[ability], "framework_version": catalog["version"] if catalog else FRAMEWORK_VERSION}


def suggest_ability(focus):
    for standard in focus.get("standards", []):
        primary = next((a for a in standard.get("abilities", []) if a["role"] == "primary"), None)
        if primary:
            return primary["dimension_id"], primary["ability_id"]
    for card in focus.get("knowledge", []):
        if card.get("capability"):
            return card["capability"]["dimension_id"], card["capability"]["ability_id"]
        if card["card_id"] in CARD_MAPPING:
            return CARD_MAPPING[card["card_id"]]
    text = " ".join(str(focus.get(key, "")) for key in ("title", "objective", "decision_evidence"))
    for words, suggestion in (
        (("风险", "边界", "承诺"), ("ai", "boundary")),
        (("评测", "评估"), ("ai", "evaluation")),
        (("验收", "复测", "实验"), ("experiment", "experiments")),
        (("定位", "证据", "归因"), ("experiment", "attribution")),
        (("用户", "洞察"), ("product", "insight")),
        (("优先级", "需求"), ("product", "requirements")),
        (("贡献", "协作"), ("product", "collaboration")),
    ):
        if any(word in text for word in words):
            return suggestion
    return "logic", "expression"
