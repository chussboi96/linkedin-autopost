from typing import List, Dict
from sqlalchemy.orm import Session
from app.models.post import Post, PostStatus
from app.services.scraper import ContentScraper
from app.services.llm_service import OllamaLLMService
from app.database.connection import get_db
from app.utils.logger import get_logger
from datetime import datetime, timedelta

logger = get_logger(__name__)

class ContentProcessor:
    def __init__(self):
        self.scraper = ContentScraper()
        self.llm_service = OllamaLLMService()
    
    def discover_and_process_content(self, db: Session):
        """Main content discovery and processing pipeline"""
        logger.info("Starting content discovery and processing")
        
        # 1. Discover new articles
        articles = self._discover_articles()
        
        if not articles:
            logger.warning("No articles discovered")
            return
        
        # 2. Filter out already processed articles
        new_articles = self._filter_existing_articles(articles, db)
        
        # 3. Process each new article
        processed_count = 0
        for article in new_articles:
            if self._process_single_article(article, db):
                processed_count += 1
        
        logger.info(f"Processed {processed_count} new articles")
    
    def _discover_articles(self) -> List[Dict]:
        """Discover articles from all sources"""
        all_articles = []
        
        # Scrape Google News
        google_articles = self.scraper.scrape_google_news()
        all_articles.extend(google_articles)
        
        # Scrape Reddit
        reddit_articles = self.scraper.scrape_reddit()
        all_articles.extend(reddit_articles)
        
        # Deduplicate
        unique_articles = self.scraper.deduplicate_articles(all_articles)
        
        logger.info(f"Discovered {len(unique_articles)} unique articles from {len(all_articles)} total")
        
        return unique_articles
    
    def _filter_existing_articles(self, articles: List[Dict], db: Session) -> List[Dict]:
        """Filter out articles that have already been processed"""
        existing_urls = {
            post.source_url for post in db.query(Post.source_url).all()
        }
        
        new_articles = [
            article for article in articles 
            if article['url'] not in existing_urls
        ]
        
        logger.info(f"Filtered to {len(new_articles)} new articles (removed {len(articles) - len(new_articles)} duplicates)")
        
        return new_articles
    
    def _process_single_article(self, article: Dict, db: Session) -> bool:
        """Process a single article: extract content, generate post, save to DB"""
        try:
            # Extract full article content
            full_content = self.scraper.get_article_content(article['url'])
            if not full_content:
                full_content = article.get('raw_content', '')
            
            if len(full_content) < 100:  # Skip articles with insufficient content
                logger.warning(f"Skipping article with insufficient content: {article['title']}")
                return False
            
            # Generate LinkedIn post
            post_text = self.llm_service.generate_linkedin_post(
                title=article['title'],
                content=full_content,
                source_url=article['url']
            )
            
            if not post_text:
                logger.error(f"Failed to generate post for article: {article['title']}")
                return False
            
            # Create database record
            post = Post(
                source_url=article['url'],
                title=article['title'],
                summary_raw=full_content[:2000],  # Store first 2000 chars
                post_text=post_text,
                topic="Generative AI",
                status=PostStatus.QUEUED,
                scheduled_at=None,  # Will be set when approved
                created_at=datetime.utcnow()
            )
            
            db.add(post)
            db.commit()
            
            logger.info(f"Successfully processed article: {article['title']}")
            return True
            
        except Exception as e:
            logger.error(f"Error processing article {article.get('title', 'Unknown')}: {e}")
            db.rollback()
            return False
    
    def schedule_approved_posts(self, db: Session):
        """Schedule approved posts for publishing"""
        from app.config.settings import settings
        
        # Get approved posts without schedule
        approved_posts = db.query(Post).filter(
            Post.status == PostStatus.APPROVED,
            Post.scheduled_at.is_(None)
        ).order_by(Post.created_at).all()
        
        if not approved_posts:
            return
        
        # Schedule posts (one per day at 6 PM)
        base_date = datetime.now().replace(
            hour=settings.POSTING_TIME_HOUR,
            minute=settings.POSTING_TIME_MINUTE,
            second=0,
            microsecond=0
        )
        
        # If it's already past posting time today, start from tomorrow
        if datetime.now().hour >= settings.POSTING_TIME_HOUR:
            base_date += timedelta(days=1)
        
        for i, post in enumerate(approved_posts):
            post.scheduled_at = base_date + timedelta(days=i)
            
        db.commit()
        
        logger.info(f"Scheduled {len(approved_posts)} approved posts")