from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from io import BytesIO
from threading import Barrier

import pytest
from matrix_support import field, identity, seed_doc, seed_org
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.documents.models import Document
from app.documents.service import upload
from app.documents.storage import UploadError
from app.extraction.jobs import claim, finish
from app.extraction.models import ProcessingJob
from app.extraction.providers import LocalProvider
from app.extraction.schema import InvoiceFields
from app.review.models import ApprovalAction, ApprovalWorkflow
from app.review.service import decide
from app.validation.invoice import Issue
from app.validation.models import InvoiceRecord
from app.validation.risk import assess
from scripts.seed_demo import invoice_pdf

pytestmark = [pytest.mark.approval_matrix, pytest.mark.financial, pytest.mark.api]


@pytest.mark.parametrize(
    ("codes", "conf", "dup", "new", "level", "count"),
    [
        (["line_mismatch"], 0.8, None, False, "high", 2),
        (["subtotal_mismatch"], 0.3, None, False, "high", 3),
        (["tax_mismatch"], 0.8, Decimal("0.750"), False, "high", 3),
        (["po_discrepancy"], 0.55, None, True, "medium", 3),
        (["po_discrepancy", "vendor_unverified"], 0.8, None, False, "medium", 2),
        (["gstin_checksum", "total_mismatch"], 0.8, Decimal("1"), True, "high", 5),
        ([], 1, None, True, "medium", 1),
        ([], 0.65, None, False, "low", 0),
    ],
)
def test_approval_risk_combines_reasons_without_double_counting(
    codes, conf, dup, new, level, count
):
    issues = [
        Issue(
            code,
            "field",
            "warning" if code in {"po_discrepancy", "vendor_unverified"} else "error",
            "Synthetic risk issue",
        )
        for code in codes
    ]
    fields = InvoiceFields(total=field("100.00", confidence=conf))
    risk = assess(issues, dup, fields, new)
    assert (risk.level, len(risk.reasons)) == (level, count)
    assert len(set(risk.reasons)) == count
    assert all("100.00" not in reason for reason in risk.reasons)


@pytest.mark.parametrize(
    ("total", "currency", "role", "action", "allowed"),
    [
        ("99.99", "INR", "accountant", "confirm", True),
        ("99.99", "INR", "org_admin", "confirm", False),
        ("100", "INR", "accountant", "confirm", True),
        ("100.01", "INR", "org_admin", "confirm", True),
        ("100.01", "INR", "finance_manager", "approve", True),
        ("100.01", "INR", "super_admin", "approve", False),
        (None, "INR", "org_admin", "approve", False),
        ("20", "USD", "org_admin", "approve", False),
    ],
)
def test_approval_threshold_checks_tenant_actor_before_recording_decision(
    client, database, settings, total, currency, role, action, allowed
) -> None:
    with Session(database, expire_on_commit=False) as db:
        org = seed_org(db)
        org.approval_threshold = Decimal("100.00")
        user, headers = identity(db, org, settings, role)
        doc, _, _ = seed_doc(
            db,
            org.id,
            user.id,
            amount=total,
            currency=currency,
            status="needs_review" if action == "confirm" else "confirmed",
        )
        db.commit()
    path = f"/organizations/{org.id}/documents/{doc.id}/review"
    result = (
        client.post(path + "/confirm", headers=headers)
        if action == "confirm"
        else client.post(path + "/decision", headers=headers, json={"action": "approve"})
    )
    assert result.status_code == (200 if allowed else 403)
    with Session(database) as db:
        entries = list(db.scalars(select(ApprovalAction)))
        assert len(entries) == int(allowed)
        if entries:
            assert entries[0].actor_id == user.id and entries[0].action == (
                "confirmed" if action == "confirm" else "approved"
            )


@pytest.mark.parametrize("case", ["second-approval", "blank-reject"])
def test_approval_duplicate_decision_and_blank_reason_cannot_add_history(
    client, database, settings, case
) -> None:
    with Session(database, expire_on_commit=False) as db:
        org = seed_org(db)
        user, headers = identity(db, org, settings)
        doc, _, _ = seed_doc(db, org.id, user.id)
        db.commit()
    url = f"/organizations/{org.id}/documents/{doc.id}/review/decision"
    if case == "second-approval":
        assert (
            client.post(url, headers=headers, json={"action": "approve"}).json()["status"]
            == "approved"
        )
        after = client.post(url, headers=headers, json={"action": "approve"})
        assert after.status_code == 409
    else:
        after = client.post(url, headers=headers, json={"action": "reject", "message": "  "})
        assert after.status_code == 422
    with Session(database) as db:
        assert db.scalar(select(func.count(ApprovalAction.id))) == (
            1 if case == "second-approval" else 0
        )
        assert db.get_one(Document, doc.id).status == (
            "approved" if case == "second-approval" else "confirmed"
        )


def test_approval_parallel_decisions_create_exactly_one_approval(database, settings) -> None:
    with Session(database, expire_on_commit=False) as db:
        org = seed_org(db)
        user, _ = identity(db, org, settings)
        doc, _, _ = seed_doc(db, org.id, user.id)
        db.commit()
    barrier = Barrier(2, timeout=15)

    def attempt() -> str:
        with Session(database) as db:
            barrier.wait()
            try:
                return decide(db, org.id, doc.id, user.id, "approved", None).status
            except UploadError as err:
                return str(err.status)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [pool.submit(attempt) for _ in range(2)]
        assert sorted(result.result(timeout=30) for result in results) == ["409", "approved"]
    with Session(database) as db:
        assert db.scalar(select(func.count(ApprovalAction.id))) == 1


def test_approval_pipeline_keeps_exact_duplicate_in_human_review(
    database,
    settings,
    tmp_path,
) -> None:
    settings.document_storage = tmp_path
    payload = invoice_pdf(61)
    fields = LocalProvider().extract(
        ["INVOICE\nVendor: Synthetic\nInvoice Number: QA-61\nTotal: 55.00"]
    )
    with Session(database, expire_on_commit=False) as db:
        org = seed_org(db)
        user, _ = identity(db, org, settings)
        for title in ("first.pdf", "renamed.pdf"):
            document = upload(db, settings, org.id, user.id, title, BytesIO(payload))
            job = db.scalar(select(ProcessingJob).where(ProcessingJob.status == "queued"))
            taken = claim(db, job.id, org.id)
            finish(
                db,
                job.id,
                org.id,
                taken[0].lease_id,
                state={
                    "document_type": "invoice",
                    "provider": "local",
                    "fields": fields,
                },
            )
        records = list(db.scalars(select(InvoiceRecord)))
        assert len(records) == 2
        assert any(
            rec.risk_level == "high" and "An exact duplicate was found." in rec.risk_reasons
            for rec in records
        )
        assert db.get_one(Document, document.id).status == "needs_review"
        assert db.scalar(select(func.count(ApprovalWorkflow.id))) == 0
