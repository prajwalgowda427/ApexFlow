from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class TicketBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=5000)
    ticket_type: Optional[str] = Field("DEV", pattern="^(IT|DEV|BUG)$")
    status: Optional[str] = Field(
        "TODO", pattern="^(TODO|IN_PROGRESS|IN_REVIEW|TESTING|DONE|BLOCKED|CANCELLED)$"
    )
    priority: Optional[str] = Field(
        "MEDIUM", pattern="^(LOW|MEDIUM|HIGH|CRITICAL|BLOCKER)$"
    )
    severity: Optional[str] = Field(
        None, pattern="^(Trivial|Minor|Major|Critical|Blocker)$"
    )
    sprint_id: Optional[int] = Field(None, gt=0)
    assignee_id: Optional[int] = Field(None, gt=0)
    story_points: Optional[int] = Field(None, ge=0, le=100)
    due_date: Optional[datetime] = None


class TicketCreate(TicketBase):
    project_id: int = Field(..., gt=0)


class TicketUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=5000)
    ticket_type: Optional[str] = Field(None, pattern="^(IT|DEV|BUG)$")
    status: Optional[str] = Field(
        None, pattern="^(TODO|IN_PROGRESS|IN_REVIEW|TESTING|DONE|BLOCKED|CANCELLED)$"
    )
    priority: Optional[str] = Field(
        None, pattern="^(LOW|MEDIUM|HIGH|CRITICAL|BLOCKER)$"
    )
    severity: Optional[str] = Field(
        None, pattern="^(Trivial|Minor|Major|Critical|Blocker)$"
    )
    sprint_id: Optional[int] = Field(None, gt=0)
    assignee_id: Optional[int] = Field(None, gt=0)
    reporter_id: Optional[int] = Field(None, gt=0)
    story_points: Optional[int] = Field(None, ge=0, le=100)
    due_date: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    resolution: Optional[str] = Field(
        None, pattern="^(Fixed|Won't Fix|Duplicate|Cannot Reproduce|By Design|Invalid)$"
    )


class CommentBase(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)


class CommentCreate(CommentBase):
    pass


class CommentOut(CommentBase):
    id: int
    ticket_id: int
    author_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TicketAttachmentOut(BaseModel):
    id: int
    file_name: str
    file_url: str
    file_size: int
    ticket_id: int
    uploaded_by_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class TicketOut(TicketBase):
    id: int
    project_id: int
    reporter_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    resolution: Optional[str] = None
    # Embedded so the ticket detail page can render comments and attachments
    # with one request.
    comments: List[CommentOut] = Field(default_factory=list)
    attachments: List[TicketAttachmentOut] = Field(default_factory=list)

    class Config:
        from_attributes = True


# Time Complexity: O(1) schema instantiation
# Space Complexity: O(1) per schema instance
