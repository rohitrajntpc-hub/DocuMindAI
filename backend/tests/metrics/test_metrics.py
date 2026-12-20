from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.documents.models import Document
from app.identity.models import Organization, User


def test_analytics_and_audit_read_real_tenant_data(
    client: TestClient,
    deliveries: dict,
    database: Engine,
) -> None:
    email = "metrics@example.com"
    password = "analytics workflow password"
    registration = {"email": email, "password": password, "organization": "Metrics"}
    assert client.post("/auth/register", json=registration).status_code == 202
    assert (
        client.post("/auth/verify-email", json={"token": deliveries[email, "verify"]}).status_code
        == 200
    )
    login = client.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    organization_id = client.get("/auth/me", headers=headers).json()["organizations"][0]["id"]
    with Session(database) as db:
        org = db.scalar(select(Organization).where(Organization.name == "Metrics"))
        user = db.scalar(select(User).where(User.email == email))
        assert org is not None and user is not None
        outside = Organization(name="Outside")
        db.add(outside)
        db.flush()
        db.add_all(
            [
                Document(
                    organization_id=org.id, created_by=user.id, title="Fixture", status="approved"
                ),
                Document(
                    organization_id=outside.id, created_by=user.id, title="Other", status="approved"
                ),
            ]
        )
        db.commit()
    endpoint = f"/organizations/{organization_id}"
    result = client.get(f"{endpoint}/analytics", headers=headers)
    assert result.status_code == 200, result.text
    assert result.json()["total_uploaded"] == 1
    assert result.json()["statuses"] == {"approved": 1}
    assert sum(row["uploaded"] for row in result.json()["monthly"]) == 1
    logs = client.get(f"{endpoint}/audit?action=organization.created", headers=headers)
    assert logs.status_code == 200
    assert [item["action"] for item in logs.json()] == ["organization.created"]
