from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, StringConstraints

Password = Annotated[str, StringConstraints(min_length=12, max_length=128)]
OpaqueToken = Annotated[str, StringConstraints(min_length=32, max_length=120)]
RoleName = Literal["org_admin", "finance_manager", "accountant", "viewer"]


class EmailInput(BaseModel):
    email: EmailStr


class Registration(EmailInput):
    password: Password
    organization: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
    ] = "My workspace"


class Credentials(EmailInput):
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class Verification(BaseModel):
    token: OpaqueToken


class PasswordReset(Verification):
    password: Password


class AccessToken(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class OrganizationView(BaseModel):
    id: UUID
    name: str
    role: str


class UserView(BaseModel):
    id: UUID
    email: EmailStr
    super_admin: bool
    organizations: list[OrganizationView]


class MemberChange(EmailInput):
    role: RoleName


class MemberView(BaseModel):
    user_id: UUID
    role: RoleName
