from datetime import timedelta
from email.message import EmailMessage
from smtplib import SMTPRecipientsRefused

import pytest
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.documents.models import Document
from app.identity.models import Membership, Organization, User
from app.identity.security import utcnow
from app.reporting import notifications
from app.reporting.models import Notification
from app.settings import Settings


def test_refused_recipient_is_redacted_and_does_not_block_next_notification(
    database: Engine, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    now = utcnow()
    refused = "refused@example.com"
    accepted = "accepted@example.com"
    with Session(database) as db:
        organization = Organization(name="Notifications")
        db.add(organization)
        db.flush()
        for index, address in enumerate((refused, accepted)):
            user = User(email=address, password_hash="unused", email_notifications=True)
            db.add(user)
            db.flush()
            db.add(
                Membership(organization_id=organization.id, user_id=user.id, role_name="viewer")
            )
            document = Document(
                organization_id=organization.id, title="Invoice", created_by=user.id
            )
            db.add(document)
            db.flush()
            db.add(
                Notification(
                    organization_id=organization.id,
                    user_id=user.id,
                    document_id=document.id,
                    action="approved",
                    created_at=now + timedelta(seconds=index),
                )
            )
        db.commit()

    attempts = []

    def send(config: Settings, message: EmailMessage) -> None:
        address = str(message["To"])
        attempts.append(address)
        if address == refused:
            raise SMTPRecipientsRefused({address: (550, b"unknown recipient")})

    monkeypatch.setattr(notifications, "engine", lambda: database)
    monkeypatch.setattr(notifications, "send_message", send)
    notifications.send_pending()

    assert attempts == [refused, accepted]
    assert refused not in caplog.text
    assert "Notification recipient refused by SMTP relay" in caplog.text
    with Session(database) as db:
        sent = dict(
            db.execute(
                select(User.email, Notification.email_sent_at).join(
                    Notification, Notification.user_id == User.id
                )
            ).tuples().all()
        )
    assert sent[refused] is None
    assert sent[accepted] is not None

