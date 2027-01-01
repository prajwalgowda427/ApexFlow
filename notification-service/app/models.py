from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, Index, UniqueConstraint
from sqlalchemy.sql import func
from app.database import Base


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False, index=True)
    title = Column(String, nullable=False, index=True)
    message = Column(Text, nullable=True)
    is_read = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    __table_args__ = (
        Index('ix_notification_user_read', 'user_id', 'is_read'),
    )

    # Time Complexity: O(1) field access
    # Space Complexity: O(1) per instance


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False, index=True)
    event_key = Column(String, nullable=False, index=True)
    enabled = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint('user_id', 'event_key', name='uq_notification_preference_user_event'),
    )

    # Time Complexity: O(1) field access
    # Space Complexity: O(1) per instance
