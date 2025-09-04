import requests
from datetime import datetime, timedelta
from typing import List, Dict
import praw
from bs4 import BeautifulSoup
from app.config.settings import settings
from app.utils.logger import get_logger
import hashlib

logger = get_logger(__name__)

class ContentScraper:
    def __init__(self):
        self.google_news_api_key = settings.GOOGLE_NEWS_API_KEY
        self.reddit_client = self._init_reddit_client()
    
    def _init_reddit_client(self):
        """Initialize Reddit client if credentials are available"""
        if all([settings.REDDIT_CLIENT_ID, settings.REDDIT_CLIENT_SECRET]):
            return praw.Reddit(
                client_id=settings.REDDIT_CLIENT_ID,
                client_secret=settings.REDDIT_CLIENT_SECRET,
                user_agent=settings.REDDIT_USER_AGENT
            )
        return None
    
    def scrape_google_news(self, query: str = "generative AI OR large language models OR LLM") -> List[Dict]:
        """Scrape Google News for AI/LLM articles"""
        articles = []
        if not self.google_news_api_key:
            logger.warning("Google News API key not configured")
            return articles
            
        try:
            url = "https://newsapi.org/v2/everything"
            params = {
                'q': query,
                'language': 'en',
                'sortBy': 'publishedAt',
                'apiKey': self.google_news_api_key,
                'from': (datetime.now() - timedelta(days=settings.ARTICLE_MAX_AGE_DAYS)).isoformat(),
                'domains': 'techcrunch.com,venturebeat.com,arstechnica.com,theverge.com,wired.com'
            }
            
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            for article in data.get('articles', []):
                if self._is_relevant_article(article.get('title', '') + ' ' + article.get('description', '')):
                    articles.append({
                        'title': article['title'],
                        'url': article['url'],
                        'published_at': datetime.fromisoformat(article['publishedAt'].replace('Z', '+00:00')),
                        'source': 'Google News',
                        'raw_content': article.get('content', '') or article.get('description', '')
                    })
                    
        except Exception as e:
            logger.error(f"Error scraping Google News: {e}")
            
        return articles
    
    def scrape_reddit(self, subreddits: List[str] = None) -> List[Dict]:
        """Scrape Reddit for AI/LLM discussions"""
        if not self.reddit_client:
            logger.warning("Reddit client not configured")
            return []
            
        if subreddits is None:
            subreddits = ['MachineLearning', 'artificial', 'OpenAI', 'ChatGPT', 'LocalLLaMA']
            
        articles = []
        cutoff_time = datetime.now() - timedelta(days=settings.ARTICLE_MAX_AGE_DAYS)
        
        try:
            for subreddit_name in subreddits:
                subreddit = self.reddit_client.subreddit(subreddit_name)
                
                for submission in subreddit.hot(limit=20):
                    submission_time = datetime.fromtimestamp(submission.created_utc)
                    
                    if (
                        submission_time > cutoff_time 
                        and submission.score > 50  # Minimum upvotes
                        and self._is_relevant_article(submission.title + ' ' + submission.selftext)
                    ):
                        articles.append({
                            'title': submission.title,
                            'url': submission.url if submission.url.startswith('http') else f"https://reddit.com{submission.permalink}",
                            'published_at': submission_time,
                            'source': f'Reddit r/{subreddit_name}',
                            'raw_content': submission.selftext[:2000] if submission.selftext else submission.title
                        })
                        
        except Exception as e:
            logger.error(f"Error scraping Reddit: {e}")
            
        return articles
    
    def _is_relevant_article(self, text: str) -> bool:
        """Check if article is relevant to AI/LLM topics"""
        ai_keywords = [
            'artificial intelligence', 'ai', 'machine learning', 'ml',
            'large language model', 'llm', 'generative ai', 'gpt',
            'transformer', 'neural network', 'deep learning',
            'openai', 'anthropic', 'google ai', 'chatbot'
        ]
        
        text_lower = text.lower()
        return any(keyword in text_lower for keyword in ai_keywords)
    
    def get_article_content(self, url: str) -> str:
        """Extract full article content from URL"""
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                              'AppleWebKit/537.36 (KHTML, like Gecko) '
                              'Chrome/91.0.4472.124 Safari/537.36'
            }
            
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
                
            # Try to find article content
            content_selectors = [
                'article', '.article-content', '.post-content',
                '.entry-content', '.content', 'main'
            ]
            
            for selector in content_selectors:
                content_elem = soup.select_one(selector)
                if content_elem:
                    return content_elem.get_text(strip=True)
                    
            # Fallback to body text
            return soup.get_text(strip=True)[:3000]  # Limit content length
            
        except Exception as e:
            logger.error(f"Error extracting content from {url}: {e}")
            return ""
    
    def deduplicate_articles(self, articles: List[Dict]) -> List[Dict]:
        """
        Remove duplicate articles based on URL and title similarity.
        This is in-memory deduplication. For DB-level deduplication,
        ContentProcessor should query Post URLs before insert.
        """
        seen_urls = set()
        seen_titles = set()
        unique_articles = []
        
        for article in articles:
            url_hash = hashlib.md5(article['url'].encode()).hexdigest()
            title_hash = hashlib.md5(article['title'].lower().encode()).hexdigest()
            
            if url_hash not in seen_urls and title_hash not in seen_titles:
                seen_urls.add(url_hash)
                seen_titles.add(title_hash)
                unique_articles.append(article)
                
        return unique_articles
