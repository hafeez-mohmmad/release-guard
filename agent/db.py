"""PostgreSQL storage for releases."""
import os

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

SCHEMA = """
CREATE TABLE IF NOT EXISTS releases (
    id         SERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    version    TEXT NOT NULL,
    score      INTEGER NOT NULL,
    decision   TEXT NOT NULL,          -- deploy, approval or block
    status     TEXT NOT NULL,          -- approved, pending, rejected or blocked
    approver   TEXT,
    outcome    TEXT,                   -- success or failed
    details    JSONB NOT NULL
)
"""


def query(sql, params=()):
    """Run one statement in its own transaction and return any rows."""
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn:
        cursor = conn.execute(sql, params)
        return cursor.fetchall() if cursor.description else []


def init():
    query(SCHEMA)


def recent_failures():
    """Failed releases among the last 5 that have an outcome."""
    return query("""SELECT count(*) AS n FROM
                    (SELECT outcome FROM releases WHERE outcome IS NOT NULL
                     ORDER BY id DESC LIMIT 5) AS last
                    WHERE outcome = 'failed'""")[0]["n"]


def add(version, score, decision, status, details):
    return query("""INSERT INTO releases (version, score, decision, status, details)
                    VALUES (%s, %s, %s, %s, %s) RETURNING *""",
                 (version, score, decision, status, Jsonb(details)))[0]


def approve(release_id, status, approver):
    """Only a pending release can be approved or rejected. Returns None otherwise."""
    rows = query("""UPDATE releases SET status = %s, approver = %s
                    WHERE id = %s AND status = 'pending' RETURNING *""",
                 (status, approver, release_id))
    return rows[0] if rows else None


def set_outcome(release_id, outcome, reason=""):
    """Only an approved release without an outcome. Returns None otherwise."""
    extra = Jsonb({"rollback": reason} if reason else {})
    rows = query("""UPDATE releases SET outcome = %s, details = details || %s
                    WHERE id = %s AND status = 'approved' AND outcome IS NULL
                    RETURNING *""", (outcome, extra, release_id))
    return rows[0] if rows else None


def latest(limit=50):
    return query("SELECT * FROM releases ORDER BY id DESC LIMIT %s", (limit,))
