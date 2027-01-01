from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Boolean, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False, index=True)
    description = Column(Text, nullable=True)
    ticket_type = Column(String, default="DEV", index=True)  # IT, DEV, BUG
    status = Column(String, default="TODO", index=True)  # TODO, IN_PROGRESS, IN_REVIEW, TESTING, DONE, BLOCKED, CANCELLED
    priority = Column(String, default="MEDIUM", index=True)  # LOW, MEDIUM, HIGH, CRITICAL, BLOCKER
    severity = Column(String, nullable=True, index=True)
    project_id = Column(Integer, nullable=False, index=True)
    sprint_id = Column(Integer, nullable=True, index=True)
    assignee_id = Column(Integer, nullable=True, index=True)
    reporter_id = Column(Integer, nullable=False, index=True)
    story_points = Column(Integer, nullable=True)
    due_date = Column(DateTime(timezone=True), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    closed_at = Column(DateTime(timezone=True), nullable=True)
    resolution = Column(String, nullable=True)

    __table_args__ = (
        Index('ix_ticket_project_status', 'project_id', 'status'),
        Index('ix_ticket_project_type', 'project_id', 'ticket_type'),
    )

    comments = relationship("Comment", back_populates="ticket", cascade="all, delete-orphan")
    attachments = relationship("TicketAttachment", back_populates="ticket", cascade="all, delete-orphan")

    # Time Complexity: O(1) field access
    # Space Complexity: O(1) per instance


class Comment(Base):
    __tablename__ = "comments"

    id = Column(Integer, primary_key=True, index=True)
    content = Column(Text, nullable=False)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False, index=True)
    author_id = Column(Integer, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    ticket = relationship("Ticket", back_populates="comments")

    # Time Complexity: O(1) field access
    # Space Complexity: O(1) per instance


class TicketAttachment(Base):
    __tablename__ = "ticket_attachments"

    id = Column(Integer, primary_key=True, index=True)
    file_name = Column(String, nullable=False)
    file_url = Column(String, nullable=False)
    file_size = Column(Integer, nullable=False)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False, index=True)
    uploaded_by_id = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    ticket = relationship("Ticket", back_populates="attachments")

    # Time Complexity: O(1) field access
    # Space Complexity: O(1) per instance
