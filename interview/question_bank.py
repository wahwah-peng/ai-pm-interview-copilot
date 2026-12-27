from dataclasses import dataclass, field

from .abilities import CARD_MAPPING, ability_snapshot


@dataclass(frozen=True)
class Question:
    id: str
    version: int
    stem: str
    source: str
    points: list[str]
    approach: str
    answer: str
    abilities: list[dict[str, str | int]]
    source_url: str | None = None
    source_ref: str | None = None
    sources: list[dict[str, str]] = field(default_factory=list)
    variants: list[str] = field(default_factory=list)


def published_questions(store):
    with store.connect() as conn:
        rows = conn.execute("""
            WITH current_questions AS (
                SELECT DISTINCT ON (question_id) *
                FROM public.interview_bank_questions
                WHERE published
                ORDER BY question_id, version DESC
            )
            SELECT q.question_id, q.version, q.stem, q.source_label,
                   q.assessment_points, q.approach, q.sample_answer,
                   jsonb_agg(jsonb_build_object(
                       'id', a.card_id, 'name', a.display_name, 'title', c.data->>'title'
                   ) ORDER BY a.position),
                   to_jsonb(q)->>'source_url', to_jsonb(q)->>'source_ref',
                   coalesce(to_jsonb(q)->'source_records', '[]'::jsonb),
                   coalesce(to_jsonb(q)->'variant_stems', '[]'::jsonb)
            FROM current_questions AS q
            JOIN public.interview_bank_question_abilities AS a
                ON (a.question_id, a.question_version) = (q.question_id, q.version)
            JOIN public.interview_ability_cards AS c
                ON (c.card_id, c.version) = (a.card_id, a.card_version)
            GROUP BY q.question_id, q.version, q.stem, q.source_label,
                     q.assessment_points, q.approach, q.sample_answer, to_jsonb(q)
            ORDER BY q.question_id
        """).fetchall()
    questions = [Question(*row) for row in rows]
    for question in questions:
        for card in question.abilities:
            classification = CARD_MAPPING.get(card["id"])
            if classification:
                card.update(ability_snapshot(*classification))
    return questions
