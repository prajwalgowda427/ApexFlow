from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth import get_current_active_user
from app.database import get_db
from app.models import Project, ProjectMember
from app.schemas import (
    ProjectCreate,
    ProjectMemberAdd,
    ProjectMemberOut,
    ProjectOut,
    ProjectUpdate,
)

router = APIRouter()


# Declared before the /{project_id} routes so GET /projects/health is a public
# health check rather than being captured as an invalid project id.
@router.get("/health")
def health():
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    return {"service": "project", "status": "ok"}


def get_project_or_404(db: Session, project_id: int) -> Project:
    # Time Complexity: O(1) - indexed primary key lookup
    # Space Complexity: O(1)
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def require_member(db: Session, project_id: int, user_id: int) -> ProjectMember:
    # Time Complexity: O(1) - unique (project_id, user_id) index lookup
    # Space Complexity: O(1)
    membership = (
        db.query(ProjectMember)
        .filter(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user_id,
        )
        .first()
    )
    if not membership:
        raise HTTPException(status_code=403, detail="Not a member of this project")
    return membership


def require_manager(db: Session, project_id: int, user_id: int) -> ProjectMember:
    membership = require_member(db, project_id, user_id)
    if membership.role not in ("ADMIN", "MANAGER"):
        raise HTTPException(status_code=403, detail="Insufficient role")
    return membership


@router.post("/", response_model=ProjectOut)
def create_project(
    project: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(1) - unique key check + insert
    # Space Complexity: O(1)
    existing = db.query(Project).filter(Project.key == project.key).first()
    if existing:
        raise HTTPException(status_code=400, detail="Project key already exists")
    db_project = Project(**project.model_dump(), owner_id=current_user["id"])
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    membership = ProjectMember(
        project_id=db_project.id, user_id=current_user["id"], role="ADMIN"
    )
    db.add(membership)
    db.commit()
    return db_project


@router.get("/", response_model=List[ProjectOut])
def list_projects(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(M + K) where M = user's memberships, K = page size
    # Space Complexity: O(K)
    memberships = (
        db.query(ProjectMember)
        .filter(ProjectMember.user_id == current_user["id"])
        .all()
    )
    project_ids = [m.project_id for m in memberships]
    if not project_ids:
        return []
    return (
        db.query(Project)
        .filter(Project.id.in_(project_ids), Project.is_archived == False)  # noqa: E712
        .order_by(Project.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/memberships/me", response_model=List[int])
def list_my_project_ids(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(M) where M = user's memberships
    # Space Complexity: O(M)
    rows = (
        db.query(ProjectMember.project_id)
        .filter(ProjectMember.user_id == current_user["id"])
        .all()
    )
    return [row[0] for row in rows]


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    project = get_project_or_404(db, project_id)
    require_member(db, project_id, current_user["id"])
    return project


@router.put("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    project_update: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    project = get_project_or_404(db, project_id)
    require_manager(db, project_id, current_user["id"])
    update_data = project_update.model_dump(exclude_unset=True)
    new_key = update_data.get("key")
    if new_key and new_key != project.key:
        duplicate = db.query(Project).filter(Project.key == new_key).first()
        if duplicate:
            raise HTTPException(status_code=400, detail="Project key already exists")
    for field, value in update_data.items():
        setattr(project, field, value)
    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(1) - soft delete (archive)
    # Space Complexity: O(1)
    project = get_project_or_404(db, project_id)
    require_manager(db, project_id, current_user["id"])
    project.is_archived = True
    db.commit()
    return None


@router.post("/{project_id}/members", response_model=ProjectMemberOut)
def add_project_member(
    project_id: int,
    member: ProjectMemberAdd,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    get_project_or_404(db, project_id)
    require_manager(db, project_id, current_user["id"])
    existing = (
        db.query(ProjectMember)
        .filter(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == member.user_id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="User already a member")
    new_member = ProjectMember(
        project_id=project_id, user_id=member.user_id, role=member.role
    )
    db.add(new_member)
    db.commit()
    db.refresh(new_member)
    return new_member


@router.get("/{project_id}/members", response_model=List[ProjectMemberOut])
def list_project_members(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(M) where M = members in the project
    # Space Complexity: O(M)
    get_project_or_404(db, project_id)
    require_member(db, project_id, current_user["id"])
    return (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project_id)
        .order_by(ProjectMember.joined_at.asc())
        .all()
    )

