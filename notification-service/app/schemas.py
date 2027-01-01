from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


class NotificationBase(BaseModel):
    user_id: int = Field(..., gt=0)
    title: str = Field(..., min_length=1, max_length=200)
    message: Optional[str] = Field(None, max_length=1000)


class NotificationCreate(NotificationBase):
    pass


class NotificationOut(NotificationBase):
    id: int
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True


class NotificationPreferences(BaseModel):
    assigned: bool = True
    comments: bool = True
    status: bool = False
    digest: bool = True


class NotificationPreferencesUpdate(BaseModel):
    assigned: Optional[bool] = None
    comments: Optional[bool] = None
    status: Optional[bool] = None
    digest: Optional[bool] = None


# Time Complexity: O(1) schema instantiation
# Space Complexity: O(1) per schema instance
