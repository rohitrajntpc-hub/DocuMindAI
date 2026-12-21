from hashlib import sha256
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from matrix_support import identity, seed_org
from PIL import Image
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.documents.models import DocumentVersion
from app.documents.service import upload
from app.documents.storage import CHUNK_SIZE, LocalStorage, UploadError
from app.settings import Settings
from scripts.seed_demo import invoice_pdf, render

pytestmark = [pytest.mark.storage_matrix, pytest.mark.security, pytest.mark.edge]


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"MZ" + bytes(32),
        b"GIF89a" + bytes(32),
        b"\x89PNG\r\n\x1a",
        b"\xff\xd8",
        b" %PDF-1.7\n",
    ],
    ids=[
        "empty",
        "renamed-exe",
        "unsupported-gif",
        "truncated-png",
        "truncated-jpeg",
        "leading-byte",
    ],
)
def test_storage_rejects_invalid_magic_with_no_file_left(tmp_path, data) -> None:
    store = LocalStorage(tmp_path)
    with pytest.raises(UploadError) as result:
        store.put(BytesIO(data), 512, None)
    assert result.value.status == 415
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("mime", ["application/pdf", "image/png", "image/jpeg"])
def test_storage_accepted_formats_preserve_bytes_and_digest(tmp_path, mime: str) -> None:
    data = invoice_pdf(30)
    if mime != "application/pdf":
        data = render(data, degraded=False)
    if mime == "image/jpeg":
        with Image.open(BytesIO(data)) as image:
            stream = BytesIO()
            image.convert("RGB").save(stream, format="JPEG")
            data = stream.getvalue()
    store = LocalStorage(tmp_path)
    stored = store.put(BytesIO(data), len(data), None)
    assert stored.mime_type == mime and stored.size == len(data)
    assert stored.digest == sha256(data).hexdigest()
    assert store.path(stored.key).read_bytes() == data


@pytest.mark.parametrize(
    ("limit", "size", "allowed"),
    [(64, 63, True), (64, 64, True), (64, 65, False), (CHUNK_SIZE, CHUNK_SIZE + 1, False)],
    ids=["below", "exact", "first-chunk-over", "second-chunk-over"],
)
def test_storage_size_boundary_is_exact_and_failure_removes_partial_blob(
    tmp_path, limit: int, size: int, allowed: bool
) -> None:
    prefix = b"%PDF-"
    store = LocalStorage(tmp_path)
    payload = prefix + b" " * (size - len(prefix))
    if allowed:
        result = store.put(BytesIO(payload), limit, None)
        assert store.path(result.key).read_bytes() == payload
    else:
        with pytest.raises(UploadError) as refused:
            store.put(BytesIO(payload), limit, None)
        assert refused.value.status == 413
        assert list(tmp_path.iterdir()) == []


@pytest.fixture
def workspace(database: Engine, settings: Settings, tmp_path):
    settings.document_storage = tmp_path / "files"
    with Session(database, expire_on_commit=False) as db:
        org = seed_org(db)
        owner, headers = identity(db, org, settings)
        _, reader = identity(db, org, settings, "viewer")
        db.commit()
    return org.id, owner.id, headers, reader


@pytest.mark.parametrize(
    ("submitted", "expected"),
    [
        ("résumé-नमूना.pdf", "résumé-नमूना.pdf"),
        ("x" * 280 + ".pdf", "x" * 255),
        (r"C:\uploads\fixture.pdf", "fixture.pdf"),
        ("/tmp/forms/final.pdf", "final.pdf"),
        (" \x00\n ", "document"),
    ],
    ids=["unicode", "over-255", "windows", "posix", "control-only"],
)
def test_storage_filename_normalization_retains_display_name_and_safe_blob_id(
    workspace, database, settings, submitted, expected
) -> None:
    org, actor, _, _ = workspace
    with Session(database) as db:
        doc = upload(db, settings, org, actor, submitted, BytesIO(invoice_pdf(32)))
        version = db.scalar(select(DocumentVersion).where(DocumentVersion.document_id == doc.id))
        assert doc.title == expected
        assert version.original_name == expected and len(version.storage_key) == 32
        assert (settings.document_storage / version.storage_key).is_file()


@pytest.mark.parametrize("scope", ["wrong-reader", "wrong-version", "wrong-document"])
def test_storage_download_grant_is_bound_to_the_exact_user_document_and_version(
    client, database, settings, workspace, scope
) -> None:
    org, actor, headers, viewer = workspace
    with Session(database) as db:
        first = upload(db, settings, org, actor, "first.pdf", BytesIO(invoice_pdf(1))).id
        upload(db, settings, org, actor, "second-version.pdf", BytesIO(invoice_pdf(2)), first)
        second = upload(db, settings, org, actor, "second.pdf", BytesIO(invoice_pdf(3))).id
    path = f"/organizations/{org}/documents/{first}/versions/1"
    ticket = client.post(f"{path}/download-ticket", headers=headers).json()["ticket"]
    target = {
        "wrong-reader": path,
        "wrong-version": path[:-1] + "2",
        "wrong-document": path.replace(str(first), str(second)),
    }[scope]
    response = client.get(
        f"{target}/content",
        headers={
            **(viewer if scope == "wrong-reader" else headers),
            "X-Download-Ticket": ticket,
        },
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Download ticket does not authorize this version"


@pytest.mark.parametrize("resource", ["details", "versions", "held-grant"])
def test_storage_soft_delete_invalidates_all_document_reads(
    client: TestClient, workspace, database, settings, resource
) -> None:
    org, actor, owner, viewer = workspace
    with Session(database) as db:
        doc = upload(db, settings, org, actor, "removed.pdf", BytesIO(invoice_pdf(4))).id
    path = f"/organizations/{org}/documents/{doc}"
    ticket = client.post(f"{path}/versions/1/download-ticket", headers=viewer).json()["ticket"]
    assert client.delete(path, headers=owner).status_code == 204
    suffix = {"details": "", "versions": "/versions", "held-grant": "/versions/1/content"}[resource]
    response = client.get(path + suffix, headers={**viewer, "X-Download-Ticket": ticket})
    assert response.status_code == 404 and response.json()["detail"] == "Document not found"


def test_storage_duplicate_content_uses_separate_blob_and_matching_digest(
    workspace, database, settings
) -> None:
    org, actor, _, _ = workspace
    payload = invoice_pdf(50)
    with Session(database) as db:
        upload(db, settings, org, actor, "first.pdf", BytesIO(payload))
        upload(db, settings, org, actor, "other.pdf", BytesIO(payload))
        rows = list(db.scalars(select(DocumentVersion)))
        assert len({row.document_id for row in rows}) == 2
        assert len({row.storage_key for row in rows}) == 2
        assert {row.content_sha256 for row in rows} == {sha256(payload).hexdigest()}
