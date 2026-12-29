"""Unit tests for scripts/render_db_bootstrap.py."""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "render_db_bootstrap.py"


def _load():
    spec = importlib.util.spec_from_file_location("render_db_bootstrap", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


bootstrap = _load()


def test_dealflow_db_name_defaults_and_rejects_invalid(monkeypatch):
    monkeypatch.delenv("DEALFLOW_DB_NAME", raising=False)
    assert bootstrap.dealflow_db_name() == "dealflow"
    monkeypatch.setenv("DEALFLOW_DB_NAME", "dealflow")
    assert bootstrap.dealflow_db_name() == "dealflow"
    monkeypatch.setenv("DEALFLOW_DB_NAME", "dealflow;drop")
    try:
        bootstrap.dealflow_db_name()
        raise AssertionError("expected invalid DEALFLOW_DB_NAME to fail")
    except ValueError:
        pass


def test_rewrite_database_url_swaps_logical_database_name():
    source = "postgresql://olufemi:secret@db.example:5432/olufemi_db?sslmode=require"
    rewritten = bootstrap.rewrite_database_url(source, "dealflow")
    assert rewritten == "postgresql://olufemi:secret@db.example:5432/dealflow?sslmode=require"
    assert "olufemi_db" not in rewritten.split("@", 1)[1]


def test_rewrite_database_url_accepts_postgres_scheme():
    source = "postgres://user:p%40ss@localhost:5432/olufemi_db"
    rewritten = bootstrap.rewrite_database_url(source, "dealflow")
    assert rewritten.endswith("/dealflow")
    assert "p%40ss" in rewritten


def test_scrub_secrets_redacts_database_urls():
    leaked = "could not connect: postgresql://olufemi:super-secret@host:5432/olufemi_db failed"
    scrubbed = bootstrap.scrub_secrets(leaked)
    assert "super-secret" not in scrubbed
    assert "postgresql://" not in scrubbed
    assert "postgres://" not in bootstrap.scrub_secrets("postgres://u:p@h/db boom")
    assert "[redacted-database-url]" in scrubbed


def test_main_scrubs_url_from_bootstrap_errors(monkeypatch, capsys):
    secret_url = "postgresql://olufemi:leaked-password@db.internal:5432/olufemi_db"

    def boom():
        raise RuntimeError(f"connection failed for {secret_url}")

    monkeypatch.setattr(bootstrap, "bootstrap", boom)
    code = bootstrap.main(["python", "-c", "pass"])
    captured = capsys.readouterr()
    assert code == 1
    assert "leaked-password" not in captured.err
    assert secret_url not in captured.err
    assert "[redacted-database-url]" in captured.err


class _FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return self._rows

    def fetchone(self):
        return self._rows[0] if self._rows else None


class _FakeTransaction:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class FakeConn:
    def __init__(self, applied=None):
        self.applied = set(applied or [])
        self.statements: list[str] = []
        self.closed = False
        self.locked = False

    def execute(self, sql, params=None):
        text = str(sql)
        self.statements.append(text)
        if "pg_advisory_lock" in text:
            self.locked = True
            return _FakeResult([(True,)])
        if "pg_advisory_unlock" in text:
            self.locked = False
            return _FakeResult([(True,)])
        if "select filename from schema_migrations" in text:
            return _FakeResult([(name,) for name in sorted(self.applied)])
        if "insert into schema_migrations" in text:
            self.applied.add(params[0])
            return _FakeResult([])
        if "from pg_database" in text:
            return _FakeResult([])
        return _FakeResult([])

    def transaction(self):
        return _FakeTransaction()

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False


def test_apply_migrations_is_idempotent(tmp_path):
    (tmp_path / "001_core.sql").write_text("select 1;")
    (tmp_path / "002_rls.sql").write_text("select 2;")
    conn = FakeConn()
    first = bootstrap.apply_migrations(conn, tmp_path)
    second = bootstrap.apply_migrations(conn, tmp_path)
    assert first == ["001_core.sql", "002_rls.sql"]
    assert second == []
    inserts = [s for s in conn.statements if "insert into schema_migrations" in s]
    assert len(inserts) == 2


def test_bootstrap_creates_db_rewrites_url_and_migrates(monkeypatch, tmp_path):
    admin_url = "postgresql://olufemi:secret@localhost:5432/olufemi_db"
    created = {"name": None}
    dealflow_conn = FakeConn()

    def fake_connect(url, autocommit=False):
        if url.endswith("/olufemi_db") or url.rstrip("/").endswith("olufemi_db"):
            admin = FakeConn()

            def execute(sql, params=None):
                text = str(sql)
                if "from pg_database" in text:
                    return _FakeResult([])
                if "create database" in text.lower() or "CREATE DATABASE" in text:
                    created["name"] = "dealflow"
                return _FakeResult([])

            admin.execute = execute
            return admin
        assert "/dealflow" in url
        return dealflow_conn

    monkeypatch.setattr(bootstrap, "_connect", fake_connect)
    monkeypatch.setattr(bootstrap, "MIGRATIONS", tmp_path)
    (tmp_path / "001_core.sql").write_text("select 1;")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("DEALFLOW_DB_NAME", raising=False)
    rewritten = bootstrap.bootstrap(admin_url)
    assert rewritten.endswith("/dealflow")
    assert os.environ["DATABASE_URL"] == rewritten
    assert created["name"] == "dealflow"
    assert any("pg_advisory_lock" in s for s in dealflow_conn.statements)
    assert any("pg_advisory_unlock" in s for s in dealflow_conn.statements)
    assert dealflow_conn.closed is True
    second = bootstrap.bootstrap(admin_url)
    assert second == rewritten
    applied_inserts = [s for s in dealflow_conn.statements if "insert into schema_migrations" in s]
    assert len(applied_inserts) == 1


def test_prepare_runtime_chdirs_to_backend_and_sets_pythonpath(monkeypatch):
    original = os.getcwd()
    try:
        os.chdir(ROOT)
        bootstrap.prepare_runtime()
        assert Path.cwd() == bootstrap.BACKEND
        assert str(bootstrap.BACKEND) in os.environ.get("PYTHONPATH", "")
        assert str(bootstrap.BACKEND) in sys.path
    finally:
        os.chdir(original)
