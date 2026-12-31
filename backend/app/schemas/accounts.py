from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

PublicRole = Literal["driver", "owner"]
RoleName = Literal["driver", "owner", "manager", "guard", "admin"]


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Register(StrictInput):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    roles: set[PublicRole] = Field(min_length=1)
    consent: Literal[True]

    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter at least two characters for your name.")
        return value


class Login(StrictInput):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UpdateProfile(StrictInput):
    name: str = Field(min_length=2, max_length=100)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter at least two characters for your name.")
        return value


class AddRoles(StrictInput):
    roles: set[PublicRole] = Field(min_length=1)


class UserView(BaseModel):
    id: int
    name: str
    email: EmailStr
    roles: list[RoleName]
    kyc_status: str
    created_at: datetime
    consent_at: datetime
    deletion_requested_at: datetime | None


class Token(BaseModel):
    access_token: str
    session_id: str
    token_type: str = "bearer"
    expires_in: int
    user: UserView
