from datetime import datetime

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ConfigDict,
)


class RegisterIn(BaseModel):

    name: str = Field(min_length=2, max_length=120)

    email: EmailStr

    phone_number: str = Field(pattern=r"^\d{10}$")

    password: str = Field(min_length=8, max_length=72)


class RegisterOtpOut(BaseModel):

    message: str

    email: EmailStr


class VerifyOtpIn(BaseModel):

    email: EmailStr

    otp: str = Field(min_length=6, max_length=6)


class ResendOtpIn(BaseModel):

    email: EmailStr


class LoginIn(BaseModel):

    email: EmailStr

    password: str = Field(min_length=1, max_length=72)


class UserOut(BaseModel):

    id: int
    name: str
    email: EmailStr
    phone_number: str
    role: str
    is_verified: bool

    model_config = ConfigDict(from_attributes=True)


class TokenOut(BaseModel):

    access_token: str

    token_type: str = "bearer"

    user: UserOut


class VerifyIn(BaseModel):

    value: str = Field(
        min_length=3,
        max_length=500,
    )


class ReportIn(BaseModel):

    entity_type: str = Field(
        pattern="^(website|phone)$"
    )

    entity_value: str = Field(
        min_length=3,
        max_length=500,
    )

    category: str = Field(
        min_length=2,
        max_length=100,
    )

    description: str = Field(
        min_length=10,
        max_length=5000,
    )


class ReportOut(BaseModel):

    id: int
    entity_type: str
    entity_value: str
    category: str
    description: str
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ModerateIn(BaseModel):

    status: str = Field(
        pattern="^(approved|rejected)$"
    )