from datetime import datetime, timezone
import pytz
from typing import Optional
import hashlib
import re

def convert_timezone(dt: datetime, target_tz: str = "Asia/Karachi") -> datetime:
    """Convert datetime to target timezone"""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    
    target_timezone = pytz.timezone(target_tz)
    return dt.astimezone(target_timezone)

def get_current_time_in_timezone(tz: str = "Asia/Karachi") -> datetime:
    """Get current time in specified timezone"""
    timezone_obj = pytz.timezone(tz)
    return datetime.now(timezone_obj)

def sanitize_text(text: str) -> str:
    """Sanitize text for safe processing"""
    if not text:
        return ""
    
    # Remove excessive whitespace
    text = re.sub(r'\s+', ' ', text.strip())
    
    # Remove potentially problematic characters
    text = re.sub(r'[^\w\s\.\,\!\?\-\(\)\"\'\/\:\;]', '', text)
    
    return text

def generate_content_hash(content: str) -> str:
    """Generate hash for content deduplication"""
    return hashlib.md5(content.lower().encode()).hexdigest()

def extract_domain(url: str) -> str:
    """Extract domain from URL"""
    from urllib.parse import urlparse
    try:
        return urlparse(url).netloc
    except:
        return ""

def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """Truncate text to specified length"""
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix

def validate_linkedin_post(post_text: str) -> tuple[bool, str]:
    """Validate LinkedIn post content"""
    if not post_text or not post_text.strip():
        return False, "Post text cannot be empty"
    
    if len(post_text) > 3000:  # LinkedIn character limit
        return False, "Post text exceeds LinkedIn character limit (3000)"
    
    # Count sentences
    sentences = [s.strip() for s in post_text.split('.') if s.strip()]
    if len(sentences) < 2:
        return False, "Post should have at least 2 sentences"
    
    # Check for source URL
    if "Source:" not in post_text and "http" not in post_text:
        return False, "Post should include source URL"
    
    return True, "Valid post"

def format_duration(seconds: int) -> str:
    """Format duration in human readable format"""
    if seconds < 60:
        return f"{seconds}s"
    elif seconds < 3600:
        return f"{seconds // 60}m {seconds % 60}s"
    else:
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        return f"{hours}h {minutes}m"