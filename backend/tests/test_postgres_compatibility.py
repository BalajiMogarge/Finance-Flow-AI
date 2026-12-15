"""Integration tests verifying full compatibility with PostgreSQL."""

from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, text


@pytest.mark.skipif(
    not os.environ.get("DATABASE_URL", "").startswith(("postgresql://", "postgresql+psycopg://")),
    reason="PostgreSQL not configured in DATABASE_URL (skipping PostgreSQL integration tests)",
)
class TestPostgreSQLCompatibility:
    @classmethod
    def setup_class(cls):
        from app.database import engine

        # Verify database is reachable
        with engine.connect() as conn:
            res = conn.execute(text("SELECT 1")).scalar()
            assert res == 1

    def test_schema_tables_exist(self):
        """Verify all core tables exist in PostgreSQL."""
        from sqlalchemy import inspect

        from app.database import engine

        inspector = inspect(engine)
        tables = inspector.get_table_names()
        assert "organizations" in tables
        assert "users" in tables
        assert "invoices" in tables
        assert "audit_logs" in tables

    def test_indexes_exist(self):
        """Verify required compound and unique indexes exist on invoices table."""
        from sqlalchemy import inspect

        from app.database import engine

        inspector = inspect(engine)
        indexes = {i["name"] for i in inspector.get_indexes("invoices")}
        assert "uq_invoices_org_sha256" in indexes
        assert "ix_invoices_org_created_at" in indexes
        assert "ix_invoices_org_status" in indexes

    def test_health_ready_probe(self):
        """Verify the health readiness probe reports connected database in PostgreSQL."""
        from app.main import app

        with TestClient(app) as client:
            resp = client.get("/api/health/ready")
            assert resp.status_code == 200
            data = resp.json()
            assert data.get("status") == "ready"
            assert data.get("database") == "connected"

    def test_crud_and_cascade_delete(self):
        """Verify tenant CRUD and database-level ON DELETE CASCADE behavior in PostgreSQL."""
        from app.database import SessionLocal
        from app.models import AuditLog, Invoice, Organization, User

        db = SessionLocal()
        try:
            org = Organization(name="Postgres Integration Test Org")
            db.add(org)
            db.commit()
            db.refresh(org)
            org_id = org.id

            user = User(
                email="postgres_test@example.com",
                hashed_password="hashed_pw_test",
                role="admin",
                organization_id=org_id,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            user_id = user.id

            inv = Invoice(
                organization_id=org_id,
                filename="test.pdf",
                sha256="abc123sha256postgrestest",
                status="completed",
                decision="APPROVE",
                confidence=0.95,
                extracted_data='{"vendor": "Test Vendor", "total": 1000.0}',
            )
            db.add(inv)
            db.commit()
            db.refresh(inv)
            inv_id = inv.id

            log = AuditLog(
                invoice_id=inv_id,
                user_id=user_id,
                action="system_approval",
                new_state="APPROVE",
            )
            db.add(log)
            db.commit()
            db.refresh(log)
            log_id = log.id

            # Verify persisted fields without loading ORM relationship collections
            assert inv.organization_id == org_id
            assert inv.get_extracted_data().get("total") == 1000.0

            # Bypass ORM relationship cascade (which nulls nullable FKs) to verify DB ON DELETE CASCADE
            db.execute(delete(Organization).where(Organization.id == org_id))
            db.commit()
            db.expire_all()

            assert db.query(Invoice).filter(Invoice.id == inv_id).first() is None
            assert db.query(AuditLog).filter(AuditLog.id == log_id).first() is None
            # User has ON DELETE SET NULL, so user remains with organization_id = None
            db_user = db.query(User).filter(User.id == user_id).first()
            if db_user:
                assert db_user.organization_id is None
                db.execute(delete(User).where(User.id == user_id))
                db.commit()
        finally:
            db.close()
