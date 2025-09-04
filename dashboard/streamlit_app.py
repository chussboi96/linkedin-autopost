import streamlit as st
from sqlalchemy.orm import Session
from datetime import datetime

from app.database.connection import get_db
from app.models.post import Post, PostStatus
from app.services.content_processor import ContentProcessor

# Initialize content processor
processor = ContentProcessor()


# ---------------------------
# Utility functions
# ---------------------------
def fetch_posts(db: Session, status: PostStatus = None):
    """Fetch posts by status"""
    query = db.query(Post)
    if status:
        query = query.filter(Post.status == status)
    return query.order_by(Post.created_at.desc()).all()


def approve_post(db: Session, post_id: int):
    """Mark post as approved"""
    post = db.query(Post).filter(Post.id == post_id).first()
    if post:
        post.status = PostStatus.APPROVED
        db.commit()
        return True
    return False


def reject_post(db: Session, post_id: int):
    """Reject post (mark as REJECTED)"""
    post = db.query(Post).filter(Post.id == post_id).first()
    if post:
        post.status = PostStatus.REJECTED
        db.commit()
        return True
    return False


def schedule_posts(db: Session):
    """Schedule approved posts"""
    processor.schedule_approved_posts(db)


def discover_content(db: Session):
    """Run content discovery pipeline"""
    processor.discover_and_process_content(db)


# ---------------------------
# Streamlit UI
# ---------------------------
st.set_page_config(
    page_title="LinkedIn AutoPost Dashboard",
    layout="wide",
)

st.title("📊 LinkedIn AutoPost Dashboard")
st.markdown("Manage discovered content, approve/reject posts, and control scheduling.")

# Create DB session
db = next(get_db())

# Sidebar
st.sidebar.header("Controls")
if st.sidebar.button("🔎 Discover New Content"):
    discover_content(db)
    st.sidebar.success("Discovery pipeline executed!")

if st.sidebar.button("📅 Schedule Approved Posts"):
    schedule_posts(db)
    st.sidebar.success("Approved posts scheduled!")

view_option = st.sidebar.radio(
    "View posts by status:",
    ["Queued", "Approved", "Rejected", "All"],
    index=0,
)

# Map sidebar choice to PostStatus
status_map = {
    "Queued": PostStatus.QUEUED,
    "Approved": PostStatus.APPROVED,
    "Rejected": PostStatus.REJECTED,
    "All": None,
}

posts = fetch_posts(db, status_map[view_option])

# Display posts
if not posts:
    st.info("No posts available for this category.")
else:
    for post in posts:
        with st.container():
            st.subheader(post.title)
            st.caption(f"Source: {post.source_url}")
            st.markdown(f"**Generated Post:**\n\n{post.post_text}")
            st.caption(
                f"Status: {post.status.value} | Created: {post.created_at.strftime('%Y-%m-%d %H:%M')}"
            )

            # Action buttons
            col1, col2, col3 = st.columns(3)
            with col1:
                if post.status == PostStatus.QUEUED:
                    if st.button("✅ Approve", key=f"approve_{post.id}"):
                        approve_post(db, post.id)
                        st.success("Post approved!")
                        st.rerun()

            with col2:
                if post.status == PostStatus.QUEUED:
                    if st.button("❌ Reject", key=f"reject_{post.id}"):
                        reject_post(db, post.id)
                        st.error("Post rejected!")
                        st.rerun()

            with col3:
                if post.scheduled_at:
                    st.info(f"📅 Scheduled for {post.scheduled_at.strftime('%Y-%m-%d %H:%M')}")
                else:
                    st.info("Not scheduled yet")
