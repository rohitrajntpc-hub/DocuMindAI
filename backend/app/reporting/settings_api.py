from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select

from app.documents.storage import UploadError
from app.identity.api import CurrentUser, Db, require_permission
from app.identity.models import Membership, Organization, User
from app.identity.security import utcnow
from app.identity.service import audit
from app.reporting.models import Notification

router = APIRouter(tags=["settings"])
Admin = Annotated[User, Depends(require_permission("organization:settings"))]


class OrganizationSettings(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    external_ai_enabled: bool
    validation_locale: Literal["IN", "US"]


class Notice(BaseModel):
    id: UUID
    organization_id: UUID
    document_id: UUID
    action: str
    read_at: datetime | None
    created_at: datetime


class EmailPreferences(BaseModel):
    email_notifications: bool


def notice(row: Notification) -> Notice:
    return Notice(
        id=row.id,
        organization_id=row.organization_id,
        document_id=row.document_id,
        action=row.action,
        read_at=row.read_at,
        created_at=row.created_at,
    )


@router.get("/organizations/{organization_id}/settings")
def settings(organization_id: UUID, db: Db, admin: Admin) -> OrganizationSettings:
    organization = db.get_one(Organization, organization_id)
    return OrganizationSettings.model_validate(
        {
            "name": organization.name,
            "external_ai_enabled": organization.external_ai_enabled,
            "validation_locale": organization.validation_locale,
        }
    )


@router.put("/organizations/{organization_id}/settings")
def update_settings(
    organization_id: UUID,
    body: OrganizationSettings,
    db: Db,
    admin: Admin,
) -> OrganizationSettings:
    organization = db.get_one(Organization, organization_id, with_for_update=True)
    organization.name = body.name
    organization.external_ai_enabled = body.external_ai_enabled
    organization.validation_locale = body.validation_locale
    audit(db, admin.id, "organization.settings_changed", organization_id)
    db.commit()
    return body


@router.get("/organizations/{organization_id}/members")
def list_members(organization_id: UUID, db: Db, admin: Admin) -> list[dict[str, str]]:
    rows = db.execute(
        select(User.email, Membership.role_name)
        .join(
            User,
            User.id == Membership.user_id,
        )
        .where(Membership.organization_id == organization_id)
        .order_by(User.email)
        .limit(200)
    )
    return [{"email": email, "role": role} for email, role in rows]


@router.get("/auth/preferences")
def preferences(user: CurrentUser) -> EmailPreferences:
    return EmailPreferences(email_notifications=user.email_notifications)


@router.put("/auth/preferences")
def update_preferences(body: EmailPreferences, db: Db, user: CurrentUser) -> EmailPreferences:
    user.email_notifications = body.email_notifications
    audit(db, user.id, "preferences.updated")
    db.commit()
    return body


@router.get("/notifications")
def notifications(
    db: Db,
    user: CurrentUser,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Notice]:
    rows = db.scalars(
        select(Notification)
        .join(
            Membership,
            (Membership.organization_id == Notification.organization_id)
            & (Membership.user_id == user.id),
        )
        .where(Notification.user_id == user.id)
        .order_by(
            Notification.created_at.desc(),
            Notification.id,
        )
        .limit(100)
        .offset(offset)
    )
    return [notice(row) for row in rows]


@router.post("/notifications/{notification_id}/read")
def mark_read(notification_id: UUID, db: Db, user: CurrentUser) -> Notice:
    row = db.scalar(
        select(Notification)
        .join(
            Membership,
            (Membership.organization_id == Notification.organization_id)
            & (Membership.user_id == user.id),
        )
        .where(
            Notification.id == notification_id,
            Notification.user_id == user.id,
        )
    )
    if row is None:
        raise UploadError(404, "Notification not found")
    row.read_at = row.read_at or utcnow()
    db.commit()
    return notice(row)
