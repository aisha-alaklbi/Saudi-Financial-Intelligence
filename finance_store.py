"""Session-isolated SQLite snapshots. Nothing is persisted to shared disk."""
from dataclasses import replace
import json
import sqlite3

from finance import Record, record_dict

SCHEMA = """
CREATE TABLE IF NOT EXISTS financial_records (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    indicator TEXT NOT NULL,
    period TEXT NOT NULL,
    payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS financial_document ON financial_records(document_id);
"""


def transact(state, operation):
    connection = sqlite3.connect(":memory:")
    try:
        if state.get("finance_database"):
            connection.deserialize(state["finance_database"])
        connection.executescript(SCHEMA)
        result = operation(connection)
        connection.commit()
        state["finance_database"] = connection.serialize()
        return result
    finally:
        connection.close()


def write(connection, records):
    connection.executemany("INSERT OR REPLACE INTO financial_records VALUES (?, ?, ?, ?, ?)", [
        (r.id, r.document_id, r.indicator, r.period, json.dumps(record_dict(r),ensure_ascii=False))
        for r in records
    ])


def save(state, records):
    transact(state, lambda conn: write(conn, records))


def read(state):
    return transact(state, lambda conn: [Record(**json.loads(row[0]))
        for row in conn.execute("SELECT payload FROM financial_records ORDER BY id")])


def remove(state, document_id):
    transact(state, lambda conn: conn.execute(
        "DELETE FROM financial_records WHERE document_id = ?", (document_id,)))


def refresh_document(state, doc):
    records = [replace(r,company=doc["company"],sector=doc["sector"],url=doc["url"])
               for r in read(state) if r.document_id == doc["id"]]
    save(state, records)
