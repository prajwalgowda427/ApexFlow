from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.access import ProjectAccess, get_project_access
from app.database import get_db
from app.models import Comment, Ticket
from app.schemas import CommentOut, CommentCreate
from app.auth import get_current_active_user

router = APIRouter()


def _comment_with_access(db: Session, comment_id: int, current_user: dict, access: ProjectAccess) -> Comment:
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    ticket = db.query(Ticket).filter(Ticket.id == comment.ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    access.ensure_member(ticket.project_id)
    if comment.author_id != current_user["id"]:
        raise HTTPException(status_code=403, detail="Not the author")
    return comment


@router.put("/{comment_id}", response_model=CommentOut)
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


@router.delete("/{comment_id}", status_code=204)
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
