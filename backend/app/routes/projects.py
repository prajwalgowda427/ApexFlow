from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Project, ProjectMember, User, Ticket
from app.schemas import (
    ProjectCreate, ProjectOut, ProjectUpdate,
    ProjectMemberAdd, ProjectMemberOut
)
from app.auth import get_current_active_user, require_role

router = APIRouter()


def get_project_or_404(db: Session, project_id: int):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def check_project_access(db: Session, project_id: int, user_id: int, required_roles: list = None):
    membership = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == user_id)
        .first()
    )
    if not membership:
        raise HTTPException(status_code=403, detail="Not a member of this project")
    if required_roles and membership.role not in required_roles:
        raise HTTPException(status_code=403, detail="Insufficient role for this project")
    return membership


@router.post("/", response_model=ProjectOut)
def create_project(
    project: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    db_project = Project(**project.model_dump(), owner_id=current_user.id)
    db.add(db_project)
    db.commit()
    db.refresh(db_project)

    # Auto-add owner as admin member
    membership = ProjectMember(project_id=db_project.id, user_id=current_user.id, role="ADMIN")
    db.add(membership)
    db.commit()
    return db_project


@router.get("/", response_model=list[ProjectOut])
def list_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    memberships = (
        db.query(ProjectMember)
        .filter(ProjectMember.user_id == current_user.id)
        .all()
    )
    project_ids = [m.project_id for m in memberships]
    return db.query(Project).filter(Project.id.in_(project_ids), Project.is_archived == False).all()


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    project = get_project_or_404(db, project_id)
    check_project_access(db, project_id, current_user.id)
    return project


@router.put("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    project_update: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    project = get_project_or_404(db, project_id)
    check_project_access(db, project_id, current_user.id, required_roles=["ADMIN"])

    for field, value in project_update.model_dump(exclude_unset=True).items():
        setattr(project, field, value)
    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    project = get_project_or_404(db, project_id)
    check_project_access(db, project_id, current_user.id, required_roles=["ADMIN"])
    project.is_archived = True
    db.commit()
    return None


@router.post("/{project_id}/members", response_model=ProjectMemberOut)
def add_project_member(
    project_id: int,
    member: ProjectMemberAdd,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    project = get_project_or_404(db, project_id)
    check_project_access(db, project_id, current_user.id, required_roles=["ADMIN"])

    user = db.query(User).filter(User.id == member.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    existing = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == member.user_id)
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="User already a member")

    new_member = ProjectMember(project_id=project_id, user_id=member.user_id, role=member.role)
    db.add(new_member)
    db.commit()
    db.refresh(new_member)
    return new_member


@router.get("/{project_id}/members", response_model=list[ProjectMemberOut])
def list_project_members(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    check_project_access(db, project_id, current_user.id)
    return (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project_id)
        .all()
    )