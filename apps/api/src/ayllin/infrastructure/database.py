"""Small DB-API adapters; repositories use PostgreSQL's positional parameter format."""

from collections.abc import Mapping

# Serialize short scheduling/outbox claims, matching SQLite's BEGIN IMMEDIATE behavior.
WRITE_LOCK = 48192751
MIGRATION_LOCK = 48192752


class Record(Mapping):
    def __init__(self, columns, values):
        self._columns = columns
        self._values = values
        self._by_name = dict(zip(columns, values, strict=True))

    def __getitem__(self, key):
        return self._values[key] if isinstance(key, (int, slice)) else self._by_name[key]

    def __iter__(self):
        return iter(self._columns)

    def __len__(self):
        return len(self._columns)


def record_factory(cursor):
    columns = tuple(c.name for c in cursor.description) if cursor.description else ()
    return lambda values: Record(columns, values)


class SqliteConnection:
    def __init__(self, connection):
        self.raw = connection

    def execute(self, query, params=()):
        # Repository SQL uses %s exclusively for bound values, never inside literals.
        return self.raw.execute(query.replace("%s", "?"), params)

    def begin_write(self):
        self.raw.execute("BEGIN IMMEDIATE")


class PostgresConnection:
    def __init__(self, connection):
        self.raw = connection

    def execute(self, query, params=()):
        return self.raw.execute(query, params or None)

    def begin_write(self):
        self.raw.execute("SELECT pg_advisory_xact_lock(%s)", (WRITE_LOCK,))
