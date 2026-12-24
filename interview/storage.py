import logging
from copy import deepcopy


class Conflict(Exception):
    pass


def connection_error_category(error):
    message = str(error).casefold()
    for category, markers in (
        ("authentication_failed", ("password authentication failed", "authentication failed")),
        ("pooler_user_unknown", ("tenant or user not found", "role does not exist")),
        ("host_resolution_failed", ("could not translate host name", "name or service not known")),
        ("connection_timeout", ("timeout expired", "timed out", "connection timeout")),
        ("network_unreachable", ("network is unreachable", "connection refused", "no route to host")),
        ("tls_failed", ("ssl", "certificate verify failed", "tls")),
        ("invalid_connection_string", ("invalid uri", "invalid percent", "invalid connection option")),
    ):
        if any(marker in message for marker in markers):
            return category
    return "unclassified"


class Postgres:
    def __init__(self, dsn):
        self.dsn = dsn

    def connect(self):
        import psycopg

        try:
            return psycopg.connect(self.dsn, connect_timeout=8)
        except (psycopg.OperationalError, psycopg.ProgrammingError) as error:
            logging.warning("database connection failure: %s", connection_error_category(error))
            raise

    def create(self, practice_id, data):
        from psycopg.types.json import Jsonb

        with self.connect() as conn:
            conn.execute(
                "INSERT INTO interview_practices (id, data) VALUES (%s, %s)",
                (practice_id, Jsonb(data)),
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
