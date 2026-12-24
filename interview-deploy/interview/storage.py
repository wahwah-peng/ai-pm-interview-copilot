from copy import deepcopy


class Conflict(Exception):
    pass


class Postgres:
    def __init__(self, dsn):
        self.dsn = dsn

    def create(self, practice_id, data):
        import psycopg
        from psycopg.types.json import Jsonb

        with psycopg.connect(self.dsn, connect_timeout=8) as conn:
            conn.execute(
                "INSERT INTO interview_practices (id, data) VALUES (%s, %s)",
                (practice_id, Jsonb(data)),
            )

    def load(self, practice_id):
        import psycopg

        with psycopg.connect(self.dsn, connect_timeout=8) as conn:
            row = conn.execute(
                "SELECT version, data FROM interview_practices WHERE id = %s",
                (practice_id,),
            ).fetchone()
        if row is None:
            raise LookupError("Practice missing")
        return row

    def save(self, practice_id, version, data):
        import psycopg
        from psycopg.types.json import Jsonb

        with psycopg.connect(self.dsn, connect_timeout=8) as conn:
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
