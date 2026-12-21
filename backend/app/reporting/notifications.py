import logging
from email.message import EmailMessage
from smtplib import SMTPRecipientsRefused
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.documents.models import Document
from app.identity.email import send_message
from app.identity.models import Membership, User
from app.identity.repository import engine
from app.identity.security import utcnow
from app.reporting.models import Notification
from app.settings import Settings

LOGGER = logging.getLogger(__name__)


def notify(db: Session, doc: Document, action: str) -> None:
    db.add(
        Notification(
            organization_id=doc.organization_id,
            user_id=doc.created_by,
            document_id=doc.id,
            action=action,
        )
    )


def send_pending() -> None:
    config = Settings()
    refused: list[UUID] = []
    for _ in range(10):
        with Session(engine()) as db:
            row = db.execute(
                select(Notification, User.email)
                .join(User, User.id == Notification.user_id)
                .join(
                    Membership,
                    (Membership.user_id == Notification.user_id)
                    & (Membership.organization_id == Notification.organization_id),
                )
                .where(Notification.email_sent_at.is_(None), User.email_notifications.is_(True))
                .where(Notification.id.not_in(refused))
                .order_by(Notification.created_at)
                .limit(1)
                .with_for_update(of=Notification, skip_locked=True),
            ).first()
            if row is None:
                return
            notification, address = row
            message = EmailMessage()
            message["From"] = config.smtp_sender
            message["To"] = address
            message["Subject"] = "DocuMind document decision"
            message.set_content(
                f"A document in your DocuMind workspace was {notification.action}.\n"
                f"Sign in at {config.public_web_url} for the review history."
            )
            try:
                send_message(config, message)
            except SMTPRecipientsRefused:
                LOGGER.warning("Notification recipient refused by SMTP relay")
                refused.append(notification.id)
                continue
            except OSError:
                LOGGER.warning("Notification delivery to SMTP relay failed")
                return
            notification.email_sent_at = utcnow()
            db.commit()
