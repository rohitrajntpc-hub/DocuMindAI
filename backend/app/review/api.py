from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, StringConstraints

from app.documents.api import Reader, Writer
from app.identity.api import Db, require_permission
from app.identity.models import User
from app.review import service

router = APIRouter(
    prefix="/organizations/{organization_id}/documents/{document_id}/review", tags=["review"]
)
Reviewer = Annotated[User, Depends(require_permission("documents:approve"))]
Message = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
FieldValue = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)]


class Edits(BaseModel):
    fields: dict[str, FieldValue | None] = Field(min_length=1, max_length=len(service.EDITABLE))


class DecisionInput(BaseModel):
    action: Literal["approve", "reject"]
    message: Message | None = None


class Comment(BaseModel):
    message: Message


@router.get("")
def status(organization_id: UUID, document_id: UUID, db: Db, reader: Reader) -> service.ReviewView:
    return service.view(db, organization_id, document_id)


@router.put("/fields")
def edit(
    organization_id: UUID,
    document_id: UUID,
    body: Edits,
    db: Db,
    writer: Writer,
) -> service.ReviewView:
    return service.edit(db, organization_id, document_id, writer.id, body.fields)


@router.post("/confirm")
def confirm(organization_id: UUID, document_id: UUID, db: Db, writer: Writer) -> service.ReviewView:
    return service.decide(db, organization_id, document_id, writer.id, "confirmed", None)


@router.post("/decision")
def decision(
    organization_id: UUID,
    document_id: UUID,
    body: DecisionInput,
    db: Db,
    reviewer: Reviewer,
) -> service.ReviewView:
    actions: dict[str, service.Decision] = {
        "approve": "approved",
        "reject": "rejected",
    }
    return service.decide(
        db, organization_id, document_id, reviewer.id, actions[body.action], body.message
    )


@router.post("/comments")
def comment(
    organization_id: UUID,
    document_id: UUID,
    body: Comment,
    db: Db,
    writer: Writer,
) -> service.ReviewView:
    return service.comment(db, organization_id, document_id, writer.id, body.message)


@router.post("/reprocess")
def reprocess(
    organization_id: UUID, document_id: UUID, db: Db, writer: Writer
) -> service.ReviewView:
    return service.reprocess(db, organization_id, document_id, writer.id)
