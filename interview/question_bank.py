from copy import deepcopy
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Question:
    id: str
    version: int
    stem: str
    source: str
    points: list[str]
    approach: str
    answer: str
    abilities: list[dict]
    source_url: str | None = None
    source_ref: str | None = None
    sources: list[dict[str, str]] = field(default_factory=list)
    variants: list[str] = field(default_factory=list)
    standard: dict = field(default_factory=dict)


def standard_snapshot(standard, catalog):
    snapshot = deepcopy(standard)
    definitions = {a["id"]: a for a in catalog["abilities"]}
    dimensions = {d["id"]: d["name"] for d in catalog["dimensions"]}
    ids = [snapshot["primary_ability"], *snapshot["secondary_abilities"]]
    snapshot["abilities"] = []
    for index, ability_id in enumerate(ids):
        definition = definitions[ability_id]
        snapshot["abilities"].append({
            "id": ability_id, "ability_id": ability_id, "name": definition["name"],
            "ability": definition["name"], "dimension_id": definition["dimension_id"],
            "dimension": dimensions[definition["dimension_id"]],
            "definition": definition["definition"], "boundary": definition["boundary"],
            "framework_version": catalog["version"],
            "role": "primary" if index == 0 else "secondary",
        })
    snapshot["ref"] = (
        f'{snapshot["question_id"]}@{snapshot["question_version"]}:{snapshot["standard_version"]}'
    )
    return snapshot


def published_questions(store):
    catalog = store.load_catalog()
    with store.connect() as conn:
        rows = conn.execute("""
            WITH current_questions AS (
                SELECT DISTINCT ON (question_id) *
                FROM public.interview_bank_questions
                WHERE published ORDER BY question_id, version DESC
            )
            SELECT q.question_id, q.version, q.stem, q.source_label,
                   q.assessment_points, q.approach, q.sample_answer,
                   to_jsonb(q)->>'source_url', to_jsonb(q)->>'source_ref',
                   coalesce(to_jsonb(q)->'source_records', '[]'::jsonb),
                   coalesce(to_jsonb(q)->'variant_stems', '[]'::jsonb), s.data,
                   coalesce(aliases.sources, '[]'::jsonb)
            FROM current_questions q
            JOIN LATERAL (
                SELECT data, status FROM public.interview_question_standards
                WHERE question_id=q.question_id AND question_version=q.version
                  AND framework_version=2 AND status IN ('published', 'retired')
                ORDER BY standard_version DESC LIMIT 1
            ) s ON s.status='published'
            LEFT JOIN LATERAL (
                SELECT jsonb_agg(source) AS sources
                FROM current_questions duplicate
                JOIN LATERAL (
                    SELECT data, status FROM public.interview_question_standards
                    WHERE question_id=duplicate.question_id AND question_version=duplicate.version
                      AND framework_version=2 AND status IN ('published', 'retired')
                    ORDER BY standard_version DESC LIMIT 1
                ) ds ON ds.status='retired' AND ds.data->>'duplicate_of'=q.question_id
                CROSS JOIN LATERAL jsonb_array_elements(
                    coalesce(to_jsonb(duplicate)->'source_records', '[]'::jsonb)
                ) source
            ) aliases ON true
            ORDER BY q.question_id
        """).fetchall()
    questions = []
    for id, version, stem, source, points, approach, answer, url, ref, sources, variants, data, aliases in rows:
        standard = standard_snapshot(data, catalog)
        all_sources = sources + [item for item in aliases if item not in sources]
        questions.append(Question(
            id, version, stem, source,
            [point["description"] for point in standard["points"]],
            approach, answer, standard["abilities"], url, ref, all_sources, variants, standard,
        ))
    return questions
