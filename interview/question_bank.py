from dataclasses import dataclass


@dataclass(frozen=True)
class Question:
    id: str
    version: int
    stem: str
    source: str
    points: list[str]
    approach: str
    answer: str
    abilities: list[dict[str, str]]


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
                   ) ORDER BY a.position)
            FROM current_questions AS q
            JOIN public.interview_bank_question_abilities AS a
                ON (a.question_id, a.question_version) = (q.question_id, q.version)
            JOIN public.interview_ability_cards AS c
                ON (c.card_id, c.version) = (a.card_id, a.card_version)
            GROUP BY q.question_id, q.version, q.stem, q.source_label,
                     q.assessment_points, q.approach, q.sample_answer
            ORDER BY q.question_id
        """).fetchall()
    return [Question(*row) for row in rows]


def filter_questions(questions, ability, keyword):
    keyword = keyword.strip().casefold()
    return [
        question for question in questions
        if (not ability or any(item["id"] == ability for item in question.abilities))
        and (not keyword or any(keyword in text.casefold() for text in (
            question.stem,
            *(item["name"] for item in question.abilities),
            *(item["title"] or "" for item in question.abilities),
        )))
    ]
