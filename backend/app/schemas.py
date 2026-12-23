from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional, List


# ---- User Schemas ----
class UserBase(BaseModel):
    email: EmailStr
    name: Optional[str] = None
    role: Optional[str] = "MEMBER"


class UserCreate(UserBase):
    password: str


class UserUpdate(BaseModel):
    name: Optional[str] = None
    image: Optional[str] = None
    role: Optional[str] = None


class UserOut(UserBase):
    id: int
    image: Optional[str] = None
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ---- Token Schemas ----
class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    email: Optional[str] = None


# ---- Project Schemas ----
class ProjectBase(BaseModel):
    name: str
    key: str
    description: Optional[str] = None


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    key: Optional[str] = None
    description: Optional[str] = None
    is_archived: Optional[bool] = None


class ProjectOut(ProjectBase):
    id: int
    owner_id: int
    is_archived: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProjectMemberOut(BaseModel):
    id: int
    user_id: int
    role: str
    joined_at: datetime
    user: UserOut

    class Config:
        from_attributes = True


class ProjectMemberAdd(BaseModel):
    user_id: int
    role: str = "MEMBER"


# ---- Ticket Schemas ----
class TicketBase(BaseModel):
    title: str
    description: Optional[str] = None
    ticket_type: Optional[str] = "DEV"
    status: Optional[str] = "TODO"
    priority: Optional[str] = "MEDIUM"
    severity: Optional[str] = None
    sprint_id: Optional[int] = None
    assignee_id: Optional[int] = None
    story_points: Optional[int] = None
    due_date: Optional[datetime] = None


class TicketCreate(TicketBase):
    project_id: int


class TicketUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    ticket_type: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    severity: Optional[str] = None
    sprint_id: Optional[int] = None
    assignee_id: Optional[int] = None
    reporter_id: Optional[int] = None
    story_points: Optional[int] = None
    due_date: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    resolution: Optional[str] = None


class TicketOut(TicketBase):
    id: int
    project_id: int
    reporter_id: int
    created_at: datetime
    updated_at: datetime
    closed_at: Optional[datetime] = None
    resolution: Optional[str] = None

    class Config:
        from_attributes = True


# ---- Comment Schemas ----
class CommentBase(BaseModel):
    content: str


class CommentCreate(CommentBase):
    pass


class CommentOut(CommentBase):
    id: int
    ticket_id: int
    author_id: int
    author: UserOut
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ---- Sprint Schemas ----
class SprintBase(BaseModel):
    name: str
    goal: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    status: Optional[str] = "PLANNING"


class SprintCreate(SprintBase):
    project_id: int


class SprintUpdate(BaseModel):
    name: Optional[str] = None
    goal: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    status: Optional[str] = None


class SprintOut(SprintBase):
    id: int
    project_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ---- Activity Log Schemas ----
class ActivityLogOut(BaseModel):
    id: int
    action: str
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    created_at: datetime
    user: Optional[UserOut] = None

    class Config:
        from_attributes = True