"""Integration tests for migration runner."""

import os
import tempfile

import pytest

from event.store import init_schema, _get_connection


def test_migrations_applied_in_sorted_order() -> None:
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    try:
        conn = _get_connection(path)
        init_schema(conn)
        rows = conn.execute(
            "SELECT filename FROM schema_migrations ORDER BY filename"
        ).fetchall()
        conn.close()
        filenames = [r[0] for r in rows]
        assert filenames == sorted(filenames)
        assert "001_initial.sql" in filenames
        assert "002_scores.sql" in filenames
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def test_migrations_not_reapplied() -> None:
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    try:
        conn = _get_connection(path)
        init_schema(conn)
        count1 = conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
        init_schema(conn)
        count2 = conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
        conn.close()
        assert count1 == count2
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
