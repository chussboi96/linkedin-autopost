import re
from app.database.connection import SessionLocal
from app.models.post import Post
from app.services.llm_service import OllamaLLMService

def clean_text(text: str) -> str:
    """Remove <think> blocks and unwanted text"""
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    cleaned = re.sub(r"(?i)(^sure.*?:|^here.*?:)", "", cleaned).strip()
    return cleaned

def fix_old_posts():
    db = SessionLocal()
    llm_service = OllamaLLMService()
    try:
        posts = db.query(Post).all()
        for post in posts:
            if post.post_text and "<think>" in post.post_text:
                cleaned = clean_text(post.post_text)
                fixed = llm_service._format_post(cleaned, post.source_url)
                print(f"[FIXED] {post.id}: {fixed[:80]}...")
                post.post_text = fixed
        db.commit()
    finally:
        db.close()

if __name__ == "__main__":
    fix_old_posts()
