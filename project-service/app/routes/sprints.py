from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import get_current_active_user
from app.database import get_db
from app.models import Project, Sprint
from app.routes.projects import get_project_or_404, require_manager, require_member
from app.schemas import SprintCreate, SprintOut, SprintUpdate

router = APIRouter()


@router.post("/", response_model=SprintOut)
def create_sprint(
    sprint: SprintCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    get_project_or_404(db, sprint.project_id)
    require_manager(db, sprint.project_id, current_user["id"])
    db_sprint = Sprint(**sprint.model_dump())
    db.add(db_sprint)
    db.commit()
    db.refresh(db_sprint)
    return db_sprint


@router.get("/", response_model=List[SprintOut])
def list_sprints(
    project_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(K) where K = page size
    # Space Complexity: O(K)
    get_project_or_404(db, project_id)
    require_member(db, project_id, current_user["id"])
    return (
        db.query(Sprint)
        .filter(Sprint.project_id == project_id)
        .order_by(Sprint.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.put("/{sprint_id}", response_model=SprintOut)
def update_sprint(
    sprint_id: int,
    sprint_update: SprintUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    sprint = db.query(Sprint).filter(Sprint.id == sprint_id).first()
    if not sprint:
        raise HTTPException(status_code=404, detail="Sprint not found")
    require_manager(db, sprint.project_id, current_user["id"])
    for field, value in sprint_update.model_dump(exclude_unset=True).items():
        setattr(sprint, field, value)
    db.commit()
    db.refresh(sprint)
    return sprint


@router.delete("/{sprint_id}", status_code=204)
def delete_sprint(
    sprint_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    sprint = db.query(Sprint).filter(Sprint.id == sprint_id).first()
    if not sprint:
        raise HTTPException(status_code=404, detail="Sprint not found")
    require_manager(db, sprint.project_id, current_user["id"])
    db.delete(sprint)
    db.commit()
    return None


@router.get("/health")
def health():
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    return {"service": "project", "status": "ok"}

