from datetime import timedelta
from decimal import Decimal

import pytest
from matrix_support import identity, seed_doc, seed_org
from sqlalchemy.orm import Session

from app.extraction.models import ProcessingJob
from app.identity.models import AuditLog
from app.identity.security import utcnow
from app.validation.models import DuplicateMatch

pytestmark = [pytest.mark.analytics_matrix, pytest.mark.api, pytest.mark.financial]


@pytest.mark.parametrize(
    "case", ["empty", "status", "deleted", "currency", "duration", "months", "duplicate", "tenant"]
)
def test_analytics_values_follow_tenant_database_rows(client, database, settings, case) -> None:
    with Session(database, expire_on_commit=False) as db:
        org = seed_org(db)
        actor, headers = identity(db, org, settings)
        start = utcnow()
        if case == "status":
            for status in ("queued", "failed", "confirmed", "approved", "rejected", "needs_review"):
                seed_doc(db, org.id, actor.id, status=status)
        if case in {"deleted", "currency", "duration", "months", "duplicate", "tenant"}:
            doc, version, record = seed_doc(db, org.id, actor.id, status="approved", amount="0.10")
        if case == "deleted":
            doc.deleted_at = start
        if case == "currency":
            seed_doc(db, org.id, actor.id, status="approved", amount="0.20")
            seed_doc(db, org.id, actor.id, status="approved", amount="4.51", currency="USD")
            seed_doc(db, org.id, actor.id, status="needs_review", amount=None)
        if case == "duration":
            db.add(
                ProcessingJob(
                    organization_id=org.id,
                    document_version_id=version.id,
                    status="completed",
                    started_at=start,
                    completed_at=start + timedelta(seconds=15),
                )
            )
            _, unfinished, _ = seed_doc(db, org.id, actor.id, status="processing")
            db.add(
                ProcessingJob(
                    organization_id=org.id,
                    document_version_id=unfinished.id,
                    status="running",
                    started_at=start - timedelta(hours=24),
                )
            )
        if case == "months":
            doc.created_at = start
            db.add(
                AuditLog(
                    actor_id=actor.id,
                    organization_id=org.id,
                    target_id=doc.id,
                    action="review.approved",
                    created_at=start,
                )
            )
        if case == "duplicate":
            _, _, match = seed_doc(db, org.id, actor.id)
            db.add(
                DuplicateMatch(
                    organization_id=org.id,
                    invoice_id=record.id,
                    matched_invoice_id=match.id,
                    reason="Identical source",
                    confidence=Decimal("1"),
                )
            )
        if case == "tenant":
            other = seed_org(db)
            seed_doc(db, other.id, actor.id, status="approved", amount="9999.99")
        db.commit()
    data = client.get(f"/organizations/{org.id}/analytics", headers=headers).json()
    if case in {"empty", "deleted"}:
        assert data["statuses"] == {} and data["total_uploaded"] == data["processed"] == 0
        assert data["total_by_currency"] == {} and data["processing_seconds"] is None
    elif case == "status":
        assert data["total_uploaded"] == 6 and data["processed"] == 4
        assert data["statuses"] == dict.fromkeys(
            ("queued", "failed", "confirmed", "approved", "rejected", "needs_review"), 1
        )
    elif case == "currency":
        assert data["total_by_currency"] == {"INR": "0.30", "USD": "4.51"}
    elif case == "duration":
        assert data["processing_seconds"] == 15.0
    elif case == "months":
        assert len(data["monthly"]) == 6
        assert data["monthly"][-1] == {
            "month": start.strftime("%Y-%m"),
            "uploaded": 1,
            "approved": 1,
        }
        assert all(row["approved"] == 0 for row in data["monthly"][:-1])
    elif case == "duplicate":
        assert data["duplicate_warnings"] == 1 and data["total_uploaded"] == 2
    else:
        assert data["total_uploaded"] == 1 and data["total_by_currency"] == {"INR": "0.10"}
