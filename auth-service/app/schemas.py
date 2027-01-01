from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field

Role = Literal["ADMIN", "MANAGER", "MEMBER", "VIEWER"]


class UserBase(BaseModel):
    email: EmailStr
    name: str = Field(..., min_length=1, max_length=100)
    role: Role = "MEMBER"


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=128)


class UserUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    image: Optional[str] = Field(None, max_length=500)
    role: Optional[Role] = None


class UserOut(BaseModel):
    id: int
    email: EmailStr
    name: Optional[str] = None
    image: Optional[str] = None
    role: str
    is_active: bool
    is_verified: bool
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    refresh_token: Optional[str] = None
    expires_in: Optional[int] = None


class TokenData(BaseModel):
    email: Optional[str] = None


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


class PasswordChange(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)


class OAuthLogin(BaseModel):
    provider: str = Field(..., min_length=1)  # google, github, microsoft
    code: str = Field(..., min_length=1, max_length=4096)
    redirect_uri: Optional[str] = Field(None, max_length=1000)


class OAuthAuthUrl(BaseModel):
    provider: str
    authorization_url: str
    state: str


class AuditLogOut(BaseModel):
    id: int
    actor_email: Optional[str] = None
    action: str
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    details: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


__all__ = [
    "AuditLogOut",
    "OAuthAuthUrl",
    "OAuthLogin",
    "PasswordChange",
    "PasswordResetConfirm",
    "PasswordResetRequest",
    "RefreshRequest",
    "Token",
    "TokenData",
    "UserBase",
    "UserCreate",
    "UserOut",
    "UserUpdate",
]

