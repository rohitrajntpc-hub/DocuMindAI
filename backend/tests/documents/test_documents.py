from pathlib import Path

from fastapi.testclient import TestClient

from app.settings import Settings

PASSWORD = "a suitable document password"
PDF = b"%PDF-1.7\nSample document\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\nImage test data"


def enroll(client: TestClient, deliveries: dict, email: str) -> tuple[str, dict[str, str]]:
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "organization": email,
        },
    )
    assert response.status_code == 202
    response = client.post("/auth/verify-email", json={"token": deliveries[email, "verify"]})
    assert response.status_code == 200
    response = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    response = client.get("/auth/me", headers=headers)
    assert response.status_code == 200
    return f"/organizations/{response.json()['organizations'][0]['id']}", headers


def test_document_versions_search_and_soft_delete(
    client: TestClient,
    deliveries: dict,
    settings: Settings,
    tmp_path: Path,
) -> None:
    settings.document_storage = tmp_path
    organization, owner = enroll(client, deliveries, "documents@example.com")
    path = f"{organization}/documents"
    created = client.post(
        path,
        headers=owner,
        files={
            "file": ("../../contract.pdf", PDF, "application/octet-stream"),
        },
    )
    assert created.status_code == 201, created.text
    document = created.json()
    assert document["title"] == "contract.pdf"
    assert document["status"] == "uploaded"
    detail = f"{path}/{document['id']}"
    assert client.get(detail, headers=owner).status_code == 200
    assert client.get(path, headers=owner, params={"q": "CONTRACT"}).json()["total"] == 1
    assert client.get(path, headers=owner, params={"q": "missing"}).json()["total"] == 0
    assert client.get(path, headers=owner, params={"limit": 1, "offset": 1}).json()["items"] == []
    second = client.post(
        f"{detail}/versions",
        headers=owner,
        files={
            "file": ("revision.png", PNG, "application/octet-stream"),
        },
    )
    assert second.status_code == 201
    versions = client.get(f"{detail}/versions", headers=owner).json()
    assert [item["number"] for item in versions] == [2, 1]
    for number, data, mime in [(1, PDF, "application/pdf"), (2, PNG, "image/png")]:
        version_path = f"{detail}/versions/{number}"
        assert client.get(f"{version_path}/content", headers=owner).status_code == 403
        grant = client.post(f"{version_path}/download-ticket", headers=owner)
        assert grant.status_code == 200
        access = {**owner, "X-Download-Ticket": grant.json()["ticket"]}
        assert (
            client.get(f"{detail}/versions/{3 - number}/content", headers=access).status_code == 403
        )
        file = client.get(f"{version_path}/content", headers=access)
        assert file.status_code == 200
        assert file.content == data
        assert file.headers["Content-Type"] == mime
        assert file.headers["X-Content-Type-Options"] == "nosniff"
        assert file.headers["Content-Disposition"].startswith("attachment")
    assert client.delete(detail, headers=owner).status_code == 204
    assert client.get(detail, headers=owner).status_code == 404
    assert client.get(f"{detail}/versions/1/content", headers=owner).status_code == 404
    assert client.get(path, headers=owner).json()["total"] == 0
    assert len(list(tmp_path.iterdir())) == 2


def test_upload_limits_and_tenant_isolation(
    client: TestClient,
    deliveries: dict,
    settings: Settings,
    tmp_path: Path,
) -> None:
    settings.document_storage = tmp_path
    settings.document_max_bytes = 64
    org_a, owner = enroll(client, deliveries, "first-docs@example.com")
    org_b, other = enroll(client, deliveries, "second-docs@example.com")
    path = f"{org_a}/documents"
    assert (
        client.post(
            path,
            headers=owner,
            files={
                "file": ("fake.pdf", b"plain text", "application/pdf"),
            },
        ).status_code
        == 415
    )
    assert (
        client.post(
            path,
            headers=owner,
            files={
                "file": ("big.pdf", PDF + b" " * 100, "application/pdf"),
            },
        ).status_code
        == 413
    )
    assert list(tmp_path.iterdir()) == []
    created = client.post(path, headers=owner, files={"file": ("test.pdf", PDF, "application/pdf")})
    assert created.status_code == 201, created.text
    doc_id = created.json()["id"]
    assert client.get(f"{org_b}/documents/{doc_id}", headers=other).status_code == 404
    assert client.get(f"{path}/{doc_id}/versions/1/content", headers=other).status_code == 403
    assert client.get(f"{path}/{doc_id}/versions/1/content").status_code == 401
    assert (
        client.put(
            f"{org_a}/members",
            headers=owner,
            json={
                "email": "second-docs@example.com",
                "role": "viewer",
            },
        ).status_code
        == 200
    )
    assert client.get(f"{path}/{doc_id}", headers=other).status_code == 200
    assert client.delete(f"{path}/{doc_id}", headers=other).status_code == 403
    assert (
        client.post(
            path,
            headers=other,
            files={
                "file": ("test.pdf", PDF, "application/pdf"),
            },
        ).status_code
        == 403
    )


def test_configured_scanner_fails_closed(
    client: TestClient,
    deliveries: dict,
    settings: Settings,
    tmp_path: Path,
) -> None:
    settings.document_storage = tmp_path
    settings.clamav_host = "127.0.0.1"
    settings.clamav_port = 1
    organization, owner = enroll(client, deliveries, "scanner@example.com")
    response = client.post(
        f"{organization}/documents",
        headers=owner,
        files={
            "file": ("test.pdf", PDF, "application/pdf"),
        },
    )
    assert response.status_code == 503
    assert list(tmp_path.iterdir()) == []
