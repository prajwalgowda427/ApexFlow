from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Notification
from app.schemas import NotificationCreate, NotificationOut

router = APIRouter()


@router.post("/", response_model=NotificationOut)
def create_notification(
    notification: NotificationCreate,
    db: Session = Depends(get_db)
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    db_notification = Notification(**notification.model_dump())
    db.add(db_notification)
    db.commit()
    db.refresh(db_notification)
    return db_notification


@router.get("/", response_model=List[NotificationOut])
def list_notifications(
    user_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    unread_only: bool = Query(False),
    db: Session = Depends(get_db)
):
    # Time Complexity: O(K) where K = matching notifications
    # Space Complexity: O(K)
    query = db.query(Notification).filter(Notification.user_id == user_id)
    if unread_only:
        query = query.filter(Notification.is_read == False)
    return query.order_by(Notification.created_at.desc()).offset(skip).limit(limit).all()


@router.put("/{notification_id}/read", response_model=NotificationOut)
def mark_as_read(
    notification_id: int,
    db: Session = Depends(get_db)
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    notification = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")
    notification.is_read = True
    db.commit()
    db.refresh(notification)
    return notification


@router.put("/{notification_id}/unread", response_model=NotificationOut)
def mark_as_unread(
    notification_id: int,
    db: Session = Depends(get_db)
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    notification = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")
    notification.is_read = False
    db.commit()
    db.refresh(notification)
    return notification


@router.get("/{user_id}/unread-count")
def get_unread_count(
    user_id: int,
    db: Session = Depends(get_db)
):
    # Time Complexity: O(1) - indexed count
    # Space Complexity: O(1)
    count = db.query(Notification).filter(
        Notification.user_id == user_id,
        Notification.is_read == False
    ).count()
    return {"user_id": user_id, "unread_count": count}


@router.get("/health")
def health():
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    return {"service": "notification", "status": "ok"}


# Time Complexity: O(1) for all route handlers
# Space Complexity: O(1) to O(K) where K = result set size