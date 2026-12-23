from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List


class ProjectBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    key: str = Field(..., min_length=1, max_length=10, pattern="^[A-Z0-9]+$")
    description: Optional[str] = Field(None, max_length=1000)


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    key: Optional[str] = Field(None, min_length=1, max_length=10, pattern="^[A-Z0-9]+$")
    description: Optional[str] = Field(None, max_length=1000)
    is_archived: Optional[bool] = None


class ProjectOut(ProjectBase):
    id: int
    owner_id: int
    is_archived: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ProjectMemberOut(BaseModel):
    id: int
    project_id: int
    user_id: int
    role: str
    joined_at: datetime

    class Config:
        from_attributes = True


class ProjectMemberAdd(BaseModel):
    user_id: int = Field(..., gt=0)
    role: str = Field("MEMBER", pattern="^(ADMIN|MANAGER|MEMBER|VIEWER)$")


class SprintBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    goal: Optional[str] = Field(None, max_length=2000)
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    status: Optional[str] = Field("PLANNING", pattern="^(PLANNING|ACTIVE|CLOSED)$")


class SprintCreate(SprintBase):
    project_id: int = Field(..., gt=0)


class SprintUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    goal: Optional[str] = Field(None, max_length=2000)
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    status: Optional[str] = Field(None, pattern="^(PLANNING|ACTIVE|CLOSED)$")


class SprintOut(SprintBase):
    id: int
    project_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# Time Complexity: O(1) schema instantiation
# Space Complexity: O(1) per schema instance