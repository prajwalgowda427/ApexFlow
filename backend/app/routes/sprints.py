from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Sprint, Project, ProjectMember, User
from app.schemas import SprintCreate, SprintOut, SprintUpdate
from app.auth import get_current_active_user

router = APIRouter()


@router.post("/", response_model=SprintOut)
def create_sprint(
    sprint: SprintCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    project = db.query(Project).filter(Project.id == sprint.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    membership = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project.id, ProjectMember.user_id == current_user.id)
        .first()
    )
    if not membership or membership.role not in ["ADMIN", "MANAGER"]:
        raise HTTPException(status_code=403, detail="Insufficient role")

    db_sprint = Sprint(**sprint.model_dump())
    db.add(db_sprint)
    db.commit()
    db.refresh(db_sprint)
    return db_sprint


@router.get("/", response_model=list[SprintOut])
def list_sprints(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    membership = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == current_user.id)
        .first()
    )
    if not membership:
        raise HTTPException(status_code=403, detail="Not a member of this project")
    return db.query(Sprint).filter(Sprint.project_id == project_id).all()


@router.put("/{sprint_id}", response_model=SprintOut)
def update_sprint(
    sprint_id: int,
    sprint_update: SprintUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    sprint = db.query(Sprint).filter(Sprint.id == sprint_id).first()
    if not sprint:
        raise HTTPException(status_code=404, detail="Sprint not found")
    membership = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == sprint.project_id, ProjectMember.user_id == current_user.id)
        .first()
    )
    if not membership or membership.role not in ["ADMIN", "MANAGER"]:
        raise HTTPException(status_code=403, detail="Insufficient role")

    for field, value in sprint_update.model_dump(exclude_unset=True).items():
        setattr(sprint, field, value)
    db.commit()
    db.refresh(sprint)
    return sprint