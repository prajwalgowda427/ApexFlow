from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.auth import get_current_active_user
from app.database import get_db
from app.models import Notification, NotificationPreference
from app.schemas import (
    NotificationCreate,
    NotificationOut,
    NotificationPreferences,
    NotificationPreferencesUpdate,
)

router = APIRouter()


# Declared before the /{notification_id} and /{user_id} routes so
# GET /notifications/health is a public health check.
@router.get("/health")
def health():
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    return {"service": "notification", "status": "ok"}


PREFERENCE_DEFAULTS = {
    "assigned": True,
    "comments": True,
    "status": False,
    "digest": True,
}


@router.post("/", response_model=NotificationOut)
def create_notification(
    notification: NotificationCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    if notification.user_id != current_user["id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot create notifications for another user",
        )
    db_notification = Notification(**notification.model_dump())
    db.add(db_notification)
    db.commit()
    db.refresh(db_notification)
    return db_notification


@router.get("/preferences", response_model=NotificationPreferences)
def get_preferences(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    rows = (
        db.query(NotificationPreference)
        .filter(NotificationPreference.user_id == current_user["id"])
        .all()
    )
    merged = dict(PREFERENCE_DEFAULTS)
    for row in rows:
        if row.event_key in merged:
            merged[row.event_key] = bool(row.enabled)
    return NotificationPreferences(**merged)


@router.put("/preferences", response_model=NotificationPreferences)
def update_preferences(
    update: NotificationPreferencesUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    changes = update.model_dump(exclude_unset=True, exclude_none=True)
    for key, value in changes.items():
        if key not in PREFERENCE_DEFAULTS:
            continue
        row = (
            db.query(NotificationPreference)
            .filter(
                NotificationPreference.user_id == current_user["id"],
                NotificationPreference.event_key == key,
            )
            .first()
        )
        if row is None:
            row = NotificationPreference(
                user_id=current_user["id"], event_key=key, enabled=bool(value)
            )
            db.add(row)
        else:
            row.enabled = bool(value)
    db.commit()
    rows = (
        db.query(NotificationPreference)
        .filter(NotificationPreference.user_id == current_user["id"])
        .all()
    )
    merged = dict(PREFERENCE_DEFAULTS)
    for row in rows:
        if row.event_key in merged:
            merged[row.event_key] = bool(row.enabled)
    return NotificationPreferences(**merged)


@router.get("/", response_model=List[NotificationOut])
def list_notifications(
    user_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    unread_only: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(K) where K = matching notifications
    # Space Complexity: O(K)
    if user_id != current_user["id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot read another user's notifications",
        )
    query = db.query(Notification).filter(Notification.user_id == user_id)
    if unread_only:
        query = query.filter(Notification.is_read == False)  # noqa: E712
    return query.order_by(Notification.created_at.desc()).offset(skip).limit(limit).all()


@router.put("/{notification_id}/read", response_model=NotificationOut)
def mark_as_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    notification = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notification or notification.user_id != current_user["id"]:
        raise HTTPException(status_code=404, detail="Notification not found")
    notification.is_read = True
    db.commit()
    db.refresh(notification)
    return notification


@router.put("/{notification_id}/unread", response_model=NotificationOut)
def mark_as_unread(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    notification = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notification or notification.user_id != current_user["id"]:
        raise HTTPException(status_code=404, detail="Notification not found")
    notification.is_read = False
    db.commit()
    db.refresh(notification)
    return notification


@router.get("/{user_id}/unread-count")
def get_unread_count(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_active_user),
):
    # Time Complexity: O(1) - indexed count
    # Space Complexity: O(1)
    if user_id != current_user["id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot read another user's unread count",
        )
    count = (
        db.query(Notification)
        .filter(Notification.user_id == user_id, Notification.is_read == False)  # noqa: E712
        .count()
    )
    return {"user_id": user_id, "unread_count": count}


# Time Complexity: O(1) for all route handlers
# Space Complexity: O(1) to O(K) where K = result set size
