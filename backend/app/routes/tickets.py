from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Ticket, Project, ProjectMember, User, Comment, ActivityLog
from app.schemas import TicketCreate, TicketOut, TicketUpdate, CommentCreate, CommentOut
from app.auth import get_current_active_user, require_role

router = APIRouter()


def get_ticket_or_404(db: Session, ticket_id: int):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


def check_ticket_access(db: Session, ticket_id: int, user_id: int):
    ticket = get_ticket_or_404(db, ticket_id)
    membership = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == ticket.project_id, ProjectMember.user_id == user_id)
        .first()
    )
    if not membership:
        raise HTTPException(status_code=403, detail="Not a member of this project")
    return ticket, membership


@router.post("/", response_model=TicketOut)
def create_ticket(
    ticket: TicketCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    project = db.query(Project).filter(Project.id == ticket.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    check_ticket_access_db = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == ticket.project_id, ProjectMember.user_id == current_user.id)
        .first()
    )
    if not check_ticket_access_db:
        raise HTTPException(status_code=403, detail="Not a member of this project")

    db_ticket = Ticket(**ticket.model_dump(), reporter_id=current_user.id)
    db.add(db_ticket)
    db.commit()
    db.refresh(db_ticket)

    # Activity log
    log = ActivityLog(
        project_id=ticket.project_id,
        ticket_id=db_ticket.id,
        user_id=current_user.id,
        action="created",
        new_value=f"Ticket '{db_ticket.title}' created"
    )
    db.add(log)
    db.commit()
    return db_ticket


@router.get("/", response_model=list[TicketOut])
def list_tickets(
    project_id: int = None,
    status: str = None,
    ticket_type: str = None,
    assignee_id: int = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    query = db.query(Ticket)

    if project_id:
        query = query.filter(Ticket.project_id == project_id)
        check_ticket_access_db = (
            db.query(ProjectMember)
            .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == current_user.id)
            .first()
        )
        if not check_ticket_access_db:
            raise HTTPException(status_code=403, detail="Not a member of this project")
    else:
        # Get all projects user is member of
        member_projects = (
            db.query(ProjectMember.project_id)
            .filter(ProjectMember.user_id == current_user.id)
            .all()
        )
        project_ids = [p[0] for p in member_projects]
        query = query.filter(Ticket.project_id.in_(project_ids))

    if status:
        query = query.filter(Ticket.status == status)
    if ticket_type:
        query = query.filter(Ticket.ticket_type == ticket_type)
    if assignee_id:
        query = query.filter(Ticket.assignee_id == assignee_id)

    return query.all()


@router.get("/{ticket_id}", response_model=TicketOut)
def get_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    ticket, membership = check_ticket_access(db, ticket_id, current_user.id)
    return ticket


@router.put("/{ticket_id}", response_model=TicketOut)
def update_ticket(
    ticket_id: int,
    ticket_update: TicketUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    ticket, membership = check_ticket_access(db, ticket_id, current_user.id)

    old_values = {}
    for field, value in ticket_update.model_dump(exclude_unset=True).items():
        old_values[field] = getattr(ticket, field)
        setattr(ticket, field, value)

    if ticket_update.status == "DONE" and not ticket.closed_at:
        ticket.closed_at = datetime.utcnow()
    elif ticket_update.status != "DONE":
        ticket.closed_at = None

    db.commit()
    db.refresh(ticket)

    # Activity log
    log = ActivityLog(
        project_id=ticket.project_id,
        ticket_id=ticket_id,
        user_id=current_user.id,
        action="updated",
        old_value=str(old_values),
        new_value=str(ticket_update.model_dump(exclude_unset=True))
    )
    db.add(log)
    db.commit()
    return ticket


@router.delete("/{ticket_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    ticket, membership = check_ticket_access(db, ticket_id, current_user.id)

    # Only reporter, assignee, or project admin can delete
    if (
        current_user.id != ticket.reporter_id
        and current_user.id != ticket.assignee_id
        and membership.role != "ADMIN"
    ):
        raise HTTPException(status_code=403, detail="Not permitted to delete this ticket")

    db.delete(ticket)
    db.commit()
    return None


# ---- Comments ----
@router.post("/{ticket_id}/comments", response_model=CommentOut)
def add_comment(
    ticket_id: int,
    comment: CommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    ticket, membership = check_ticket_access(db, ticket_id, current_user.id)

    db_comment = Comment(**comment.model_dump(), ticket_id=ticket_id, author_id=current_user.id)
    db.add(db_comment)
    db.commit()
    db.refresh(db_comment)

    log = ActivityLog(
        project_id=ticket.project_id,
        ticket_id=ticket_id,
        user_id=current_user.id,
        action="commented",
        new_value=f"Comment added on ticket #{ticket_id}"
    )
    db.add(log)
    db.commit()
    return db_comment


@router.get("/{ticket_id}/comments", response_model=list[CommentOut])
def list_comments(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    ticket, membership = check_ticket_access(db, ticket_id, current_user.id)
    return (
        db.query(Comment)
        .filter(Comment.ticket_id == ticket_id)
        .order_by(Comment.created_at.asc())
        .all()
    )