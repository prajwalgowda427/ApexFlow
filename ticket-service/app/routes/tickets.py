import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, selectinload

from app.access import ProjectAccess, get_project_access
from app.auth import get_current_active_user
from app.database import get_db
from app.models import Comment, Ticket, TicketAttachment
from app.schemas import (
    CommentCreate,
    CommentOut,
    TicketAttachmentOut,
    TicketCreate,
    TicketOut,
    TicketUpdate,
)

router = APIRouter()


# Declared before the /{ticket_id} routes so GET /tickets/health is a public
# health check rather than being captured as an invalid ticket id.
@router.get("/health")
def health():
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    return {"service": "ticket", "status": "ok"}

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", os.path.join(tempfile.gettempdir(), "apexflow_uploads")))
MAX_UPLOAD_BYTES = max(1, int(os.getenv("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024))))


def _upload_path(attachment_id: int) -> Path:
    return UPLOAD_DIR / f"{attachment_id}.bin"


def _ticket_with_access(db: Session, ticket_id: int, access: ProjectAccess) -> Ticket:
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    access.ensure_member(ticket.project_id)
    return ticket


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
    current_user: dict = Depends(get_current_active_user),
    access: ProjectAccess = Depends(get_project_access),
):
    # Time Complexity: O(1) - single insert + one membership check
    # Space Complexity: O(1) - one record
    access.ensure_member(ticket.project_id)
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
    current_user: dict = Depends(get_current_active_user),
    access: ProjectAccess = Depends(get_project_access),
):
    # Time Complexity: O(log N + K) with indexed filters
    # Space Complexity: O(K) where K = limit (max 1000)
    # Comments are eager-loaded in a single extra query (avoids N+1 queries).
    if project_id:
        access.ensure_member(project_id)
        allowed_projects = {project_id}
    else:
        allowed_projects = access.member_project_ids()
        if allowed_projects is not None and not allowed_projects:
            return []

    query = db.query(Ticket).options(selectinload(Ticket.comments), selectinload(Ticket.attachments))
    if allowed_projects is not None:
        query = query.filter(Ticket.project_id.in_(allowed_projects))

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
    current_user: dict = Depends(get_current_active_user),
    access: ProjectAccess = Depends(get_project_access),
):
    # Time Complexity: O(1) - indexed primary key lookup (+ comments)
    # Space Complexity: O(C) where C = comments on the ticket
    ticket = (
        db.query(Ticket)
        .options(selectinload(Ticket.comments), selectinload(Ticket.attachments))
        .filter(Ticket.id == ticket_id)
        .first()
    )
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    access.ensure_member(ticket.project_id)
    return ticket


@router.put("/{ticket_id}", response_model=TicketOut)
def update_ticket(
    ticket_id: int,
    ticket_update: TicketUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
    access: ProjectAccess = Depends(get_project_access),
):
    # Time Complexity: O(1) - fixed fields, indexed lookup
    # Space Complexity: O(1)
    ticket = _ticket_with_access(db, ticket_id, access)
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
    current_user: dict = Depends(get_current_active_user),
    access: ProjectAccess = Depends(get_project_access),
):
    # Time Complexity: O(1) - indexed lookup + delete
    # Space Complexity: O(1)
    ticket = _ticket_with_access(db, ticket_id, access)
    for attachment in list(ticket.attachments):
        try:
            _upload_path(attachment.id).unlink(missing_ok=True)
        except OSError:
            pass
    db.delete(ticket)
    db.commit()
    return None


# ---- Comments ----
@router.post("/{ticket_id}/comments", response_model=CommentOut)
def add_comment(
    ticket_id: int,
    comment: CommentCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
    access: ProjectAccess = Depends(get_project_access),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    _ticket_with_access(db, ticket_id, access)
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
    current_user: dict = Depends(get_current_active_user),
    access: ProjectAccess = Depends(get_project_access),
):
    # Time Complexity: O(K) where K = number of comments for ticket
    # Space Complexity: O(K)
    _ticket_with_access(db, ticket_id, access)
    return (
        db.query(Comment)
        .filter(Comment.ticket_id == ticket_id)
        .order_by(Comment.created_at.asc())
        .offset(skip)
        .limit(limit)
        .all()
    )


def _comment_with_access(db: Session, comment_id: int, current_user: dict, access: ProjectAccess) -> Comment:
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    _ticket_with_access(db, comment.ticket_id, access)
    if comment.author_id != current_user["id"]:
        raise HTTPException(status_code=403, detail="Not the author")
    return comment


@router.put("/comments/{comment_id}", response_model=CommentOut)
def update_comment(
    comment_id: int,
    comment_update: CommentCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
    access: ProjectAccess = Depends(get_project_access),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    comment = _comment_with_access(db, comment_id, current_user, access)
    comment.content = comment_update.content
    db.commit()
    db.refresh(comment)
    return comment


@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
    access: ProjectAccess = Depends(get_project_access),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    comment = _comment_with_access(db, comment_id, current_user, access)
    db.delete(comment)
    db.commit()
    return None


# ---- Attachments ----
@router.post("/{ticket_id}/attachments/upload", response_model=TicketAttachmentOut)
async def upload_attachment(
    ticket_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
    access: ProjectAccess = Depends(get_project_access),
):
    """Store the uploaded binary on the persistent uploads volume."""
    _ticket_with_access(db, ticket_id, access)
    filename = os.path.basename(file.filename or "upload.bin") or "upload.bin"
    chunks = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Attachment exceeds {MAX_UPLOAD_BYTES} bytes",
            )
        chunks.append(chunk)
    attachment = TicketAttachment(
        file_name=filename,
        file_url="",
        file_size=total,
        ticket_id=ticket_id,
        uploaded_by_id=current_user["id"],
    )
    db.add(attachment)
    db.flush()
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = _upload_path(attachment.id)
    try:
        path.write_bytes(b"".join(chunks))
    except OSError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not store attachment")
    attachment.file_url = f"/tickets/attachments/{attachment.id}/download"
    db.commit()
    db.refresh(attachment)
    return attachment


@router.post("/{ticket_id}/attachments", response_model=TicketAttachmentOut)
def add_attachment(
    ticket_id: int,
    file_name: str,
    file_url: str,
    file_size: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
    access: ProjectAccess = Depends(get_project_access),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    _ticket_with_access(db, ticket_id, access)
    attachment = TicketAttachment(
        file_name=file_name,
        file_url=file_url,
        file_size=file_size,
        ticket_id=ticket_id,
        uploaded_by_id=current_user["id"],
    )
    db.add(attachment)
    db.commit()
    db.refresh(attachment)
    return attachment


@router.get("/{ticket_id}/attachments", response_model=List[TicketAttachmentOut])
def list_attachments(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
    access: ProjectAccess = Depends(get_project_access),
):
    # Time Complexity: O(A) where A = attachments for ticket
    # Space Complexity: O(A)
    _ticket_with_access(db, ticket_id, access)
    return db.query(TicketAttachment).filter(TicketAttachment.ticket_id == ticket_id).all()


@router.get("/attachments/{attachment_id}/download")
def download_attachment(
    attachment_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
    access: ProjectAccess = Depends(get_project_access),
):
    attachment = db.query(TicketAttachment).filter(TicketAttachment.id == attachment_id).first()
    if not attachment:
        raise HTTPException(status_code=404, detail="Attachment not found")
    _ticket_with_access(db, attachment.ticket_id, access)
    path = _upload_path(attachment.id)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Attachment file not found")
    return FileResponse(
        path,
        filename=attachment.file_name,
        media_type="application/octet-stream",
    )


@router.delete("/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_attachment(
    attachment_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
    access: ProjectAccess = Depends(get_project_access),
):
    attachment = db.query(TicketAttachment).filter(TicketAttachment.id == attachment_id).first()
    if not attachment:
        raise HTTPException(status_code=404, detail="Attachment not found")
    _ticket_with_access(db, attachment.ticket_id, access)
    try:
        _upload_path(attachment.id).unlink(missing_ok=True)
    except OSError:
        pass
    db.delete(attachment)
    db.commit()
    return None

