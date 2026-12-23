from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session, selectinload
from app.database import get_db
from app.models import Ticket, Comment, TicketAttachment
from app.schemas import TicketCreate, TicketOut, TicketUpdate, CommentCreate, CommentOut, TicketAttachmentOut
from app.auth import get_current_active_user

router = APIRouter()


def get_ticket_or_404(db: Session, ticket_id: int):
    # Time Complexity: O(1) - indexed primary key lookup
    # Space Complexity: O(1)
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


@router.post("/", response_model=TicketOut)
def create_ticket(
    ticket: TicketCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user)
):
    # Time Complexity: O(1) - single insert
    # Space Complexity: O(1) - one record
    db_ticket = Ticket(**ticket.model_dump(), reporter_id=current_user["id"])
    db.add(db_ticket)
    db.commit()
    db.refresh(db_ticket)
    return db_ticket


@router.get("/", response_model=List[TicketOut])
def list_tickets(
    project_id: Optional[int] = Query(None, gt=0),
    status: Optional[str] = Query(None, pattern="^(TODO|IN_PROGRESS|IN_REVIEW|TESTING|DONE|BLOCKED|CANCELLED)$"),
    ticket_type: Optional[str] = Query(None, pattern="^(IT|DEV|BUG)$"),
    priority: Optional[str] = Query(None, pattern="^(LOW|MEDIUM|HIGH|CRITICAL|BLOCKER)$"),
    assignee_id: Optional[int] = Query(None, gt=0),
    reporter_id: Optional[int] = Query(None, gt=0),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user)
):
    # Time Complexity: O(log N + K) with indexed filters
    # Space Complexity: O(K) where K = limit (max 1000)
    # Comments are eager-loaded in a single extra query (avoids N+1 queries).
    query = db.query(Ticket).options(selectinload(Ticket.comments))

    if project_id:
        query = query.filter(Ticket.project_id == project_id)
    if status:
        query = query.filter(Ticket.status == status)
    if ticket_type:
        query = query.filter(Ticket.ticket_type == ticket_type)
    if priority:
        query = query.filter(Ticket.priority == priority)
    if assignee_id:
        query = query.filter(Ticket.assignee_id == assignee_id)
    if reporter_id:
        query = query.filter(Ticket.reporter_id == reporter_id)

    return query.offset(skip).limit(limit).all()


@router.get("/{ticket_id}", response_model=TicketOut)
def get_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user)
):
    # Time Complexity: O(1) - indexed primary key lookup (+ comments)
    # Space Complexity: O(C) where C = comments on the ticket
    ticket = (
        db.query(Ticket)
        .options(selectinload(Ticket.comments))
        .filter(Ticket.id == ticket_id)
        .first()
    )
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


@router.put("/{ticket_id}", response_model=TicketOut)
def update_ticket(
    ticket_id: int,
    ticket_update: TicketUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user)
):
    # Time Complexity: O(1) - fixed fields, indexed lookup
    # Space Complexity: O(1)
    ticket = get_ticket_or_404(db, ticket_id)
    update_data = ticket_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(ticket, field, value)

    # Only touch closed_at when the request actually changes the status.
    new_status = update_data.get("status")
    if new_status == "DONE":
        if ticket.closed_at is None:
            ticket.closed_at = datetime.now(timezone.utc)
    elif new_status is not None:
        ticket.closed_at = None

    db.commit()
    db.refresh(ticket)
    return ticket


@router.delete("/{ticket_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user)
):
    # Time Complexity: O(1) - indexed lookup + delete
    # Space Complexity: O(1)
    ticket = get_ticket_or_404(db, ticket_id)
    db.delete(ticket)
    db.commit()
    return None


# ---- Comments ----
@router.post("/{ticket_id}/comments", response_model=CommentOut)
def add_comment(
    ticket_id: int,
    comment: CommentCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user)
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    get_ticket_or_404(db, ticket_id)
    db_comment = Comment(**comment.model_dump(), ticket_id=ticket_id, author_id=current_user["id"])
    db.add(db_comment)
    db.commit()
    db.refresh(db_comment)
    return db_comment


@router.get("/{ticket_id}/comments", response_model=List[CommentOut])
def list_comments(
    ticket_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user)
):
    # Time Complexity: O(K) where K = number of comments for ticket
    # Space Complexity: O(K)
    get_ticket_or_404(db, ticket_id)
    return (
        db.query(Comment)
        .filter(Comment.ticket_id == ticket_id)
        .order_by(Comment.created_at.asc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.put("/comments/{comment_id}", response_model=CommentOut)
def update_comment(
    comment_id: int,
    comment_update: CommentCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user)
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    if comment.author_id != current_user["id"]:
        raise HTTPException(status_code=403, detail="Not the author")
    comment.content = comment_update.content
    db.commit()
    db.refresh(comment)
    return comment


@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user)
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    if comment.author_id != current_user["id"]:
        raise HTTPException(status_code=403, detail="Not the author")
    db.delete(comment)
    db.commit()
    return None


# ---- Attachments ----
@router.post("/{ticket_id}/attachments", response_model=TicketAttachmentOut)
def add_attachment(
    ticket_id: int,
    file_name: str,
    file_url: str,
    file_size: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user)
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    get_ticket_or_404(db, ticket_id)
    attachment = TicketAttachment(
        file_name=file_name,
        file_url=file_url,
        file_size=file_size,
        ticket_id=ticket_id,
        uploaded_by_id=current_user["id"]
    )
    db.add(attachment)
    db.commit()
    db.refresh(attachment)
    return attachment


@router.get("/{ticket_id}/attachments", response_model=List[TicketAttachmentOut])
def list_attachments(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user)
):
    # Time Complexity: O(A) where A = attachments for ticket
    # Space Complexity: O(A)
    get_ticket_or_404(db, ticket_id)
    return db.query(TicketAttachment).filter(TicketAttachment.ticket_id == ticket_id).all()


@router.get("/health")
def health():
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    return {"service": "ticket", "status": "ok"}