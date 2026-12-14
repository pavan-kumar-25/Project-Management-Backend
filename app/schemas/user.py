from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

VALID_ROLES = ("AE", "PM", "TL", "HR", "User", "Admin", "Super Admin")
AppRoleLiteral = Literal["AE", "PM", "TL", "HR", "User", "Admin", "Super Admin"]


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class SetPasswordIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def password_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Password cannot be blank or whitespace only")
        return value


class UserCreateIn(BaseModel):
    email: EmailStr
    fullName: str = Field(min_length=1, max_length=255)
    username: str | None = Field(default=None, max_length=255)
    role: AppRoleLiteral = "User"
    designation: str | None = Field(default=None, max_length=255)
    emp_id: str | None = Field(default=None, max_length=255)
    company: str | None = Field(default=None, max_length=255)
    employmentType: str | None = Field(default=None, max_length=255)

    @field_validator("fullName")
    @classmethod
    def full_name_not_blank(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Full name cannot be blank")
        return trimmed


class UserCreateBody(BaseModel):
    data: UserCreateIn


class UserRoleUpdateIn(BaseModel):
    role: AppRoleLiteral


class UserRoleUpdateBody(BaseModel):
    data: UserRoleUpdateIn


class UserDeactivateIn(BaseModel):
    reason: str | None = Field(default=None, max_length=255)


class UserDeactivateBody(BaseModel):
    data: UserDeactivateIn = Field(default_factory=UserDeactivateIn)


class UserOut(BaseModel):
    """Serialized with the field names the frontend's NeoStatsUser type uses."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    documentId: str = Field(validation_alias="document_id")
    username: str
    email: str
    fullName: str | None = Field(default=None, validation_alias="full_name")
    role: str
    MCI_ADMIN: bool = Field(validation_alias="mci_admin")
    designation: str | None = None
    emp_id: str | None = None
    Company: str | None = Field(default=None, validation_alias="company")
    Employment_Type: str | None = Field(default=None, validation_alias="employment_type")
    employmentStatus: str | None = Field(default=None, validation_alias="employment_status")
    deactivatedAt: datetime | None = Field(default=None, validation_alias="deactivated_at")
    deactivationReason: str | None = Field(default=None, validation_alias="deactivation_reason")
