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
        with self.connect() as conn:
            rows = conn.execute(
                """WITH query AS (SELECT %s::text[] AS terms)
                SELECT data, search_terms, examples.items
                FROM public.interview_ability_cards AS card
                CROSS JOIN query
                CROSS JOIN LATERAL (
                    SELECT coalesce(jsonb_agg(to_jsonb(example) - 'relevance'
                                              ORDER BY example.relevance DESC, example.question_id), '[]'::jsonb) AS items
                    FROM (
                        SELECT q.question_id, q.version, q.stem, q.assessment_points,
                               left(q.approach, 240) AS approach, to_jsonb(q)->>'source_url' AS source_url,
                               match.relevance
                        FROM public.interview_bank_question_abilities AS a
                        JOIN public.interview_bank_questions AS q
                            ON (q.question_id, q.version) = (a.question_id, a.question_version)
                        CROSS JOIN LATERAL (
                            SELECT count(*) FILTER (
                                WHERE strpos(lower(q.stem || ' ' || array_to_string(q.assessment_points, ' ')), term) > 0
                            ) AS relevance
                            FROM unnest(query.terms) AS terms(term)
                        ) AS match
                        WHERE a.card_id = card.card_id
                          AND q.published AND to_jsonb(q)->>'source_url' IS NOT NULL
                          AND q.version = (
                              SELECT max(latest.version) FROM public.interview_bank_questions AS latest
                              WHERE latest.question_id = q.question_id AND latest.published
                          )
                          AND match.relevance > 0
                        ORDER BY match.relevance DESC, a.position, q.question_id
                        LIMIT 2
                    ) AS example
                ) AS examples
                WHERE usage_status = 'ingest' AND search_terms && query.terms
                  AND version = (
                      SELECT max(newer.version)
                      FROM public.interview_ability_cards AS newer
                      WHERE newer.card_id = card.card_id AND newer.usage_status = 'ingest'
                  )""",
                (terms,),
            ).fetchall()
        return [dict(card, search_terms=terms, question_examples=examples) for card, terms, examples in rows]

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
