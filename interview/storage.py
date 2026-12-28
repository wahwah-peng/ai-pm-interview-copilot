import logging
import json
from contextlib import contextmanager
import socket
from copy import deepcopy


class Conflict(Exception):
    pass


def connection_error_category(error):
    message = str(error).casefold()
    if getattr(error, "sqlstate", None) == "28P01":
        return "authentication_failed"
    for category, markers in (
        ("authentication_failed", ("password authentication failed", "authentication failed")),
        ("pooler_user_unknown", ("tenant or user not found", "role does not exist")),
        ("host_resolution_failed", ("could not translate host name", "name or service not known")),
        ("connection_timeout", ("timeout expired", "timed out", "connection timeout")),
        ("network_unreachable", ("network is unreachable", "connection refused", "no route to host")),
        ("tls_failed", ("ssl", "certificate verify failed", "tls")),
        ("invalid_connection_string", ("invalid uri", "invalid percent", "invalid connection option",
                                       "missing key-value separator", "invalid integer", "invalid port")),
        ("access_rejected", ("pg_hba.conf", "not allowed to connect", "network restriction")),
        ("pooler_unavailable", ("server closed the connection", "too many connections",
                                "max client connections", "pool timeout", "circuit breaker")),
    ):
        if any(marker in message for marker in markers):
            return category
    return "unclassified"


def pooler_probe(dsn):
    from psycopg import Error
    from psycopg.conninfo import conninfo_to_dict

    try:
        options = conninfo_to_dict(dsn)
        host = options.get("host", "")
        port = int(options.get("port", "5432"))
    except (Error, ValueError):
        return "dsn_invalid"
    if not host.endswith(".pooler.supabase.com"):
        return "dsn_host_not_supabase_pooler"
    if port != 5432:
        return "dsn_port_not_session_pooler"
    if not options.get("user", "").startswith("postgres."):
        return "dsn_pooler_user_unexpected"
    password = options.get("password", "")
    if not password or password == "[YOUR-PASSWORD]":
        return "dsn_password_missing"
    try:
        with socket.create_connection((host, port), timeout=3):
            return "pooler_tcp_reachable"
    except socket.gaierror:
        return "pooler_dns_failed"
    except TimeoutError:
        return "pooler_tcp_timeout"
    except OSError:
        return "pooler_tcp_failed"


class Postgres:
    def __init__(self, dsn, user_id=None, record_source="practice"):
        self.dsn = dsn
        self.user_id = user_id
        self.record_source = record_source
        self._catalog = None

    def raw_connect(self):
        import psycopg

        try:
            return psycopg.connect(self.dsn, connect_timeout=8)
        except (psycopg.OperationalError, psycopg.ProgrammingError) as error:
            category = connection_error_category(error)
            logging.warning("database connection failure: %s", category)
            if category == "unclassified":
                logging.warning("database connection probe: %s", pooler_probe(self.dsn))
            raise

    @contextmanager
    def connect(self):
        if not self.user_id:
            raise PermissionError("Authentication required")
        with self.raw_connect() as conn:
            # SET LOCAL prevents an owner-capable connection from bypassing personal RLS.
            conn.execute("SET LOCAL ROLE authenticated")
            conn.execute("SELECT set_config('request.jwt.claims', %s, true)",
                         (json.dumps({"sub": str(self.user_id), "role": "authenticated"}),))
            yield conn

    def load_catalog(self):
        if self._catalog is None:
            with self.connect() as conn:
                row = conn.execute(
                    """SELECT f.version, f.data->'dimensions',
                              jsonb_agg(jsonb_build_object(
                                  'id', a.ability_id, 'dimension_id', a.dimension_id,
                                  'name', a.name, 'definition', a.definition, 'boundary', a.boundary
                              ) ORDER BY a.ability_id)
                       FROM public.interview_capability_frameworks f
                       JOIN public.interview_capabilities a ON a.framework_version=f.version
                       WHERE f.version=2 AND f.status='published'
                       GROUP BY f.version, f.data"""
                ).fetchone()
            if row is None:
                raise ValueError("V5 capability framework missing")
            self._catalog = {"version": row[0], "dimensions": row[1], "abilities": row[2]}
        return self._catalog

    def recent_focuses(self, materials):
        with self.connect() as conn:
            rows = conn.execute(
                """SELECT data->'focuses', data->'turns'
                   FROM public.interview_practices
                   WHERE owner_id = %s AND created_at >= now() - interval '30 days'
                     AND jsonb_array_length(data->'turns') > 0
                   ORDER BY updated_at DESC, id DESC
                   LIMIT 12""",
                (self.user_id,),
            ).fetchall()
        history = []
        for focuses, turns in rows:
            for turn in turns:
                if turn["depth"] != 0:
                    continue
                focus = focuses[turn["focus"]]
                scene = focus.get("project_evidence")
                if scene and scene in materials["project"]:
                    history.append({key: focus[key] for key in (
                        "project_evidence", "objective", "decision_evidence", "question", "decision_type",
                    ) if key in focus})
        return history

    def ability_candidates(self, terms):
        if not terms:
            return []
        catalog = self.load_catalog()
        from .question_bank import standard_snapshot
        from .abilities import ability_snapshot

        with self.connect() as conn:
            rows = conn.execute(
                """WITH query AS (SELECT %s::text[] AS terms)
                SELECT card.data, card.search_terms, examples.items, mapping.ability_id
                FROM public.interview_ability_cards AS card
                JOIN public.interview_card_capabilities mapping
                    ON (mapping.card_id, mapping.card_version)=(card.card_id, card.version)
                   AND mapping.framework_version=2
                CROSS JOIN query
                CROSS JOIN LATERAL (
                    SELECT coalesce(jsonb_agg(to_jsonb(example) - 'relevance'
                        ORDER BY example.relevance DESC, example.question_id), '[]'::jsonb) AS items
                    FROM (
                        SELECT q.question_id, q.version, q.stem, q.approach,
                               q.source_label, to_jsonb(q)->>'source_url' AS source_url,
                               s.data AS standard, hit.relevance
                        FROM public.interview_bank_questions q
                        JOIN LATERAL (
                            SELECT data, status FROM public.interview_question_standards
                            WHERE question_id=q.question_id AND question_version=q.version
                              AND framework_version=2 AND status IN ('published', 'retired')
                            ORDER BY standard_version DESC LIMIT 1
                        ) s ON s.status='published'
                        CROSS JOIN LATERAL (
                            SELECT count(*) FILTER (
                                WHERE strpos(lower(q.stem || ' ' || (s.data->'points')::text), term)>0
                            ) AS relevance FROM unnest(query.terms) AS terms(term)
                        ) hit
                        WHERE q.published
                          AND (s.data->>'primary_ability'=mapping.ability_id
                               OR s.data->'secondary_abilities' ? mapping.ability_id)
                          AND q.version=(SELECT max(latest.version)
                              FROM public.interview_bank_questions latest
                              WHERE latest.question_id=q.question_id AND latest.published)
                          AND hit.relevance>0
                        ORDER BY hit.relevance DESC, q.question_id LIMIT 2
                    ) example
                ) examples
                WHERE card.usage_status IN ('ingest', 'v5_ingest') AND card.search_terms && query.terms
                  AND card.version=(SELECT max(newer.version)
                      FROM public.interview_ability_cards newer
                      WHERE newer.card_id=card.card_id AND newer.usage_status IN ('ingest', 'v5_ingest'))""",
                (terms,),
            ).fetchall()
        cards = []
        definitions = {ability["id"]: ability for ability in catalog["abilities"]}
        for data, search, examples, ability_id in rows:
            for example in examples:
                example["standard"] = standard_snapshot(example["standard"], catalog)
            definition = definitions[ability_id]
            capability = ability_snapshot(definition["dimension_id"], ability_id, catalog)
            cards.append(dict(data, search_terms=search, question_examples=examples, capability=capability))
        return cards

    def create(self, practice_id, data):
        from psycopg.types.json import Jsonb

        with self.connect() as conn:
            conn.execute(
                "INSERT INTO interview_practices (id, owner_id, data) VALUES (%s, %s, %s)",
                (practice_id, self.user_id, Jsonb(dict(data, record_source=self.record_source))),
            )

    def load(self, practice_id):
        with self.connect() as conn:
            row = conn.execute(
                "SELECT version, data FROM interview_practices WHERE id = %s",
                (practice_id,),
            ).fetchone()
        if row is None:
            raise LookupError("Practice missing")
        return row

    def save(self, practice_id, version, data):
        from psycopg.types.json import Jsonb

        with self.connect() as conn:
            result = conn.execute(
                """UPDATE interview_practices
                SET version = version + 1, data = %s, updated_at = now()
                WHERE id = %s AND version = %s""",
                (Jsonb(data), practice_id, version),
            )
            if result.rowcount != 1:
                raise Conflict()


class Memory:
    def __init__(self):
        self.records = {}

    def create(self, practice_id, data):
        self.records[practice_id] = (0, deepcopy(data))

    def load(self, practice_id):
        return deepcopy(self.records[practice_id])

    def save(self, practice_id, version, data):
        if self.records[practice_id][0] != version:
            raise Conflict()
        self.records[practice_id] = (version + 1, deepcopy(data))
