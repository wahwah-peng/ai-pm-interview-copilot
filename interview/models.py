from typing import NotRequired, TypedDict


class Materials(TypedDict):
    project: str
    jd: str
    company: str


class Focus(TypedDict):
    title: str
    objective: NotRequired[str]
    decision_evidence: NotRequired[str]
    decision_type: NotRequired[str]
    knowledge: NotRequired[list[dict]]
    standards: NotRequired[list[dict]]
    question_type: NotRequired[str]
    standard_status: NotRequired[str]
    retrieval: NotRequired[dict]
    jd_evidence: str
    project_evidence: str
    question: str


class FollowUp(TypedDict):
    question: str
    source_id: str
    quote: str
    gap: str
    probe_type: NotRequired[str]
    assessment_value: NotRequired[str]


class Turn(TypedDict):
    id: str
    focus: int
    depth: int
    question: str
    answer: str
    followup: NotRequired[FollowUp]


class Annotation(TypedDict):
    kind: str
    quote: str
    analysis: NotRequired[str]
    intent: NotRequired[str]
    strength: NotRequired[str]
    weakness: NotRequired[str]
    reference: NotRequired[str]
    fix: str
    offset: int


class Feedback(TypedDict):
    answer_points: NotRequired[list[str]]
    turn_id: str
    intent: NotRequired[str]
    related_turn_id: NotRequired[str | None]
    annotations: NotRequired[list[Annotation]]
    observation: str
    suggestion: str
    reference: str


class Review(TypedDict):
    schema_version: NotRequired[int]
    review_revision: NotRequired[str]
    priority: str
    items: list[Feedback]


class Practice(TypedDict):
    materials: Materials
    phase: str
    focuses: list[Focus]
    turns: list[Turn]
    review: Review | None
