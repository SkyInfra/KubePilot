"""SQLite-backed observations, incident lifecycle snapshots, and audit history."""

from datetime import UTC, datetime

from sqlalchemy import JSON, Column, Integer, MetaData, String, Table, create_engine, select

from .config import DATABASE

metadata = MetaData()
records = Table(
    "records",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("kind", String(40), nullable=False, index=True),
    Column("at", String(40), nullable=False),
    Column("payload", JSON, nullable=False),
)


def now():
    return datetime.now(UTC).isoformat(timespec="milliseconds")


class Storage:
    def __init__(self, url=DATABASE):
        self.engine = create_engine(url)
        metadata.create_all(self.engine)

    def add(self, kind, payload):
        with self.engine.begin() as connection:
            return connection.execute(
                records.insert().values(kind=kind, at=now(), payload=payload)
            ).inserted_primary_key[0]

    def recent(self, kind, limit=100):
        with self.engine.connect() as connection:
            rows = connection.execute(
                select(records)
                .where(records.c.kind == kind)
                .order_by(records.c.id.desc())
                .limit(limit)
            )
            return [{"id": row.id, "recorded_at": row.at, **row.payload} for row in rows]
