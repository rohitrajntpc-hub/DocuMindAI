import csv
from datetime import timedelta
from io import StringIO

import pymupdf
import pytest
from matrix_support import identity, seed_doc, seed_org
from sqlalchemy.orm import Session

from app.identity.models import AuditLog
from app.identity.security import utcnow
from scripts.seed_demo import invoice_pdf

pytestmark = [pytest.mark.audit_matrix, pytest.mark.api, pytest.mark.financial]


@pytest.mark.parametrize("action", ["upload", "version", "delete", "member", "settings"])
def test_audit_sensitive_api_records_actor_scope_and_correct_target(
    client, database, settings, tmp_path, action
) -> None:
    settings.document_storage = tmp_path
    with Session(database, expire_on_commit=False) as db:
        org = seed_org(db)
        actor, headers = identity(db, org, settings)
        member, _ = identity(db, org, settings, "outsider")
        doc, _, _ = seed_doc(db, org.id, actor.id)
        db.commit()
    scope = f"/organizations/{org.id}"
    doc_path = f"{scope}/documents/{doc.id}"
    files = {"file": ("fixture.pdf", invoice_pdf(70))}
    if action == "upload":
        response = client.post(f"{scope}/documents", headers=headers, files=files)
        expected, target = "document.uploaded", response.json()["id"]
    elif action == "version":
        response = client.post(f"{doc_path}/versions", headers=headers, files=files)
        expected, target = "document.version_uploaded", str(doc.id)
    elif action == "delete":
        response = client.delete(doc_path, headers=headers)
        expected, target = "document.deleted", str(doc.id)
    elif action == "member":
        response = client.put(
            f"{scope}/members", headers=headers, json={"email": member.email, "role": "viewer"}
        )
        expected, target = "membership.changed", str(member.id)
    else:
        response = client.put(
            f"{scope}/settings",
            headers=headers,
            json={
                "name": "Fixture renamed",
                "validation_locale": "IN",
                "external_ai_enabled": False,
            },
        )
        expected, target = "organization.settings_changed", None
    assert response.status_code < 300
    results = client.get(f"{scope}/audit", headers=headers, params={"action": expected}).json()
    assert [row["target_id"] for row in results] == [target]
    assert results[0]["actor_id"] == str(actor.id) and results[0]["created_at"]
    assert member.email not in str(results)


@pytest.mark.parametrize("filter_action", ["review.approved", None], ids=["filter", "paging"])
def test_audit_query_filters_or_pages_chronological_tenant_events(
    client, database, settings, filter_action
) -> None:
    with Session(database, expire_on_commit=False) as db:
        org, other = seed_org(db), seed_org(db)
        user, headers = identity(db, org, settings)
        older, _, _ = seed_doc(db, org.id, user.id, title="Older")
        newer, _, _ = seed_doc(db, org.id, user.id, title="Newer")
        db.add_all(
            [
                AuditLog(
                    actor_id=user.id,
                    organization_id=org.id,
                    target_id=older.id,
                    action="review.approved",
                    created_at=utcnow() - timedelta(seconds=10),
                ),
                AuditLog(
                    actor_id=user.id,
                    organization_id=org.id,
                    target_id=newer.id,
                    action="review.edited",
                    created_at=utcnow(),
                ),
                AuditLog(
                    actor_id=user.id,
                    organization_id=other.id,
                    target_id=other.id,
                    action="review.approved",
                    created_at=utcnow(),
                ),
            ]
        )
        db.commit()
    params = {"action": filter_action} if filter_action else {"limit": 1, "offset": 1}
    response = client.get(f"/organizations/{org.id}/audit", headers=headers, params=params)
    assert [(row["action"], row["target_id"]) for row in response.json()] == [
        ("review.approved", str(older.id))
    ]


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("+SUM(1,1)", "'+SUM(1,1)"),
        ("-1+2", "'-1+2"),
        ("@FORMULA", "'@FORMULA"),
        ('Synthetic, "quoted".pdf', 'Synthetic, "quoted".pdf'),
    ],
)
def test_reports_csv_preserves_decimal_and_escapes_spreadsheet_sensitive_title(
    client, database, settings, title, expected
) -> None:
    with Session(database, expire_on_commit=False) as db:
        org = seed_org(db)
        user, headers = identity(db, org, settings)
        seed_doc(db, org.id, user.id, title=title, amount="1000.09", currency="USD")
        db.commit()
    result = client.get(f"/organizations/{org.id}/reports/invoices/csv", headers=headers)
    rows = list(csv.DictReader(StringIO(result.content.decode("utf-8-sig"))))
    assert [(r["Document"], r["Currency"], r["Total"]) for r in rows] == [
        (expected, "USD", "1000.09")
    ]
    assert result.headers["cache-control"] == "private, no-store"


def test_reports_pdf_paginated_document_contains_every_row_once(client, database, settings) -> None:
    with Session(database, expire_on_commit=False) as db:
        org = seed_org(db)
        user, headers = identity(db, org, settings)
        for i in range(31):
            seed_doc(db, org.id, user.id, title=f"Fixture document {i:03d}.pdf")
        db.commit()
    response = client.get(f"/organizations/{org.id}/reports/invoices/pdf", headers=headers)
    with pymupdf.open(stream=response.content, filetype="pdf") as report:
        assert len(report) == 2
        exported = "\n".join(page.get_text() for page in report)
        assert all(exported.count(f"Fixture document {i:03d}.pdf") == 1 for i in range(31))
