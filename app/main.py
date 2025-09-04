from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta
import uvicorn

from app.database.connection import get_db, create_tables
from app.models.post import Post, PostStatus
from app.tasks.celery_tasks import (
    discover_content_task, 
    publish_scheduled_posts_task, 
    test_linkedin_connection_task
)
from app.utils.logger import get_logger
from pydantic import BaseModel

logger = get_logger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="LinkedIn Auto-Post Generator API",
    description="Automated content discovery and LinkedIn posting system",
    version="1.0.0"
)

# Create database tables on startup
@app.on_event("startup")
async def startup_event():
    create_tables()
    logger.info("Database tables created")

# Pydantic models for API
class PostResponse(BaseModel):
    id: str
    title: str
    post_text: str
    status: str
    source_url: str
    created_at: datetime
    scheduled_at: Optional[datetime]
    retries: int
    notes: Optional[str]

class PostUpdate(BaseModel):
    post_text: Optional[str] = None
    status: Optional[str] = None
    scheduled_at: Optional[datetime] = None
    notes: Optional[str] = None

class TaskResponse(BaseModel):
    task_id: str
    status: str
    message: str

# API Endpoints
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.utcnow()}

@app.get("/posts", response_model=List[PostResponse])
async def get_posts(
    status: Optional[str] = Query(None),
    limit: int = Query(50, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """Get posts with optional filtering"""
    query = db.query(Post)
    
    if status:
        try:
            status_enum = PostStatus(status.upper())
            query = query.filter(Post.status == status_enum)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid status value")
    
    posts = query.order_by(Post.created_at.desc()).offset(offset).limit(limit).all()
    
    return [
        PostResponse(
            id=str(post.id),
            title=post.title,
            post_text=post.post_text or "",
            status=post.status.value,
            source_url=post.source_url,
            created_at=post.created_at,
            scheduled_at=post.scheduled_at,
            retries=post.retries,
            notes=post.notes
        )
        for post in posts
    ]

@app.get("/posts/{post_id}", response_model=PostResponse)
async def get_post(post_id: str, db: Session = Depends(get_db)):
    """Get a specific post by ID"""
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    
    return PostResponse(
        id=str(post.id),
        title=post.title,
        post_text=post.post_text or "",
        status=post.status.value,
        source_url=post.source_url,
        created_at=post.created_at,
        scheduled_at=post.scheduled_at,
        retries=post.retries,
        notes=post.notes
    )

@app.put("/posts/{post_id}", response_model=PostResponse)
async def update_post(
    post_id: str, 
    update_data: PostUpdate, 
    db: Session = Depends(get_db)
):
    """Update a post"""
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    
    if update_data.post_text is not None:
        post.post_text = update_data.post_text
    
    if update_data.status is not None:
        try:
            post.status = PostStatus(update_data.status.upper())
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid status value")
    
    if update_data.scheduled_at is not None:
        post.scheduled_at = update_data.scheduled_at
    
    if update_data.notes is not None:
        post.notes = update_data.notes
    
    post.updated_at = datetime.utcnow()
    
    db.commit()
    db.refresh(post)
    
    return PostResponse(
        id=str(post.id),
        title=post.title,
        post_text=post.post_text or "",
        status=post.status.value,
        source_url=post.source_url,
        created_at=post.created_at,
        scheduled_at=post.scheduled_at,
        retries=post.retries,
        notes=post.notes
    )

@app.post("/posts/{post_id}/approve")
async def approve_post(post_id: str, db: Session = Depends(get_db)):
    """Approve a post for publishing"""
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    
    post.status = PostStatus.APPROVED
    post.updated_at = datetime.utcnow()
    
    db.commit()
    
    return {"message": "Post approved", "post_id": post_id}

@app.post("/posts/{post_id}/reject")
async def reject_post(post_id: str, db: Session = Depends(get_db)):
    """Reject a post"""
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    
    post.status = PostStatus.REJECTED
    post.updated_at = datetime.utcnow()
    
    db.commit()
    
    return {"message": "Post rejected", "post_id": post_id}

@app.post("/tasks/discover-content", response_model=TaskResponse)
async def trigger_content_discovery():
    """Manually trigger content discovery"""
    task = discover_content_task.delay()
    
    return TaskResponse(
        task_id=task.id,
        status="started",
        message="Content discovery task started"
    )

@app.post("/tasks/publish-posts", response_model=TaskResponse)
async def trigger_post_publishing():
    """Manually trigger post publishing"""
    task = publish_scheduled_posts_task.delay()
    
    return TaskResponse(
        task_id=task.id,
        status="started",
        message="Post publishing task started"
    )

@app.post("/tasks/test-linkedin", response_model=TaskResponse)
async def test_linkedin_connection():
    """Test LinkedIn connection"""
    task = test_linkedin_connection_task.delay()
    
    return TaskResponse(
        task_id=task.id,
        status="started",
        message="LinkedIn connection test started"
    )

@app.get("/stats")
async def get_stats(db: Session = Depends(get_db)):
    """Get system statistics"""
    stats = {}
    
    # Count posts by status
    for status in PostStatus:
        count = db.query(Post).filter(Post.status == status).count()
        stats[status.value.lower()] = count
    
    # Recent activity
    last_24h = datetime.utcnow() - timedelta(hours=24)
    stats['posts_last_24h'] = db.query(Post).filter(Post.created_at >= last_24h).count()
    
    # Next scheduled post
    next_post = db.query(Post).filter(
        Post.status == PostStatus.APPROVED,
        Post.scheduled_at.isnot(None)
    ).order_by(Post.scheduled_at).first()
    
    stats['next_scheduled'] = next_post.scheduled_at if next_post else None
    
    return stats

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)