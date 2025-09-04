# app/models/post.py

from datetime import datetime
from enum import Enum
from sqlalchemy import Column, String, DateTime, Text, Enum as SQLEnum, Integer
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.dialects.postgresql import UUID
import uuid

Base = declarative_base()

class PostStatus(str, Enum):
    """Lifecycle status of a LinkedIn post in the pipeline."""
    QUEUED = "QUEUED"          # Just discovered, waiting for review
    APPROVED = "APPROVED"      # Approved by human editor, waiting to be scheduled
    SCHEDULED = "SCHEDULED"    # Has a scheduled time for posting
    POSTED = "POSTED"          # Successfully published to LinkedIn
    FAILED = "FAILED"          # Tried posting but failed
    REJECTED = "REJECTED"      # Rejected during review

class Post(Base):
    """Database model representing an article-to-post transformation."""

    __tablename__ = "posts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)

    # Article metadata
    source_url = Column(String(500), nullable=False, unique=True, index=True)
    title = Column(String(500), nullable=False)
    summary_raw = Column(Text, nullable=True)  # raw extracted content / first 2000 chars
    topic = Column(String(100), nullable=True, default="Generative AI")
    notes = Column(Text, nullable=True)

    # AI-generated LinkedIn post
    post_text = Column(Text, nullable=False)

    # Workflow status
    status = Column(SQLEnum(PostStatus, name="post_status"), nullable=False, default=PostStatus.QUEUED)
    scheduled_at = Column(DateTime, nullable=True)
    posted_at = Column(DateTime, nullable=True)

    # Audit fields
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    retries = Column(Integer, default=0, nullable=False)

    def __repr__(self):
        return f"<Post(id={self.id}, title='{self.title[:30]}...', status={self.status})>"
