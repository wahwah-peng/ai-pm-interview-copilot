from typing import TypedDict


class Materials(TypedDict):
    project: str
    jd: str
    company: str


class Focus(TypedDict):
    title: str
    jd_evidence: str
    project_evidence: str
    question: str


class Turn(TypedDict):
    id: str
    focus: int
    depth: int
    question: str
    answer: str


class Feedback(TypedDict):
    turn_id: str
    observation: str
    suggestion: str
    reference: str


class Review(TypedDict):
    priority: str
    items: list[Feedback]


class Practice(TypedDict):
    materials: Materials
    phase: str
    focuses: list[Focus]
    turns: list[Turn]
    review: Review | None
