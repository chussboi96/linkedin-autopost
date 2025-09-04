from celery import Celery
from celery.schedules import crontab
from app.config.settings import settings
from app.database.connection import SessionLocal
from app.services.content_processor import ContentProcessor
from app.services.publisher import LinkedInPublisher
from app.utils.logger import get_logger

logger = get_logger(__name__)

# Initialize Celery
celery_app = Celery(
    "linkedin_autopost",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.tasks.celery_tasks"]
)

# Configure Celery Beat schedule
celery_app.conf.beat_schedule = {
    'discover-content': {
        'task': 'app.tasks.celery_tasks.discover_content_task',
        'schedule': crontab(minute=0, hour='*/4'),  # Every 4 hours
    },
    'publish-posts': {
        'task': 'app.tasks.celery_tasks.publish_scheduled_posts_task',
        'schedule': crontab(minute=0, hour=settings.POSTING_TIME_HOUR),  # Daily at configured hour
    },
    'schedule-approved-posts': {
        'task': 'app.tasks.celery_tasks.schedule_approved_posts_task',
        'schedule': crontab(minute=30, hour='*/6'),  # Every 6 hours at :30
    }
}

celery_app.conf.timezone = settings.TIMEZONE


@celery_app.task(bind=True, max_retries=2)
def discover_content_task(self):
    """Celery task to discover and process new content"""
    db = SessionLocal()
    try:
        logger.info("Running discover_content_task")
        processor = ContentProcessor()
        processor.discover_and_process_content(db)
        logger.info("discover_content_task completed")
    except Exception as e:
        logger.error(f"discover_content_task failed: {e}")
        raise self.retry(exc=e, countdown=120)
    finally:
        db.close()


@celery_app.task(bind=True, max_retries=2)
def publish_scheduled_posts_task(self):
    """Celery task to publish scheduled posts"""
    db = SessionLocal()
    try:
        logger.info("Running publish_scheduled_posts_task")
        publisher = LinkedInPublisher()
        publisher.publish_scheduled_posts(db)
        logger.info("publish_scheduled_posts_task completed")
    except Exception as e:
        logger.error(f"publish_scheduled_posts_task failed: {e}")
        raise self.retry(exc=e, countdown=300)  # wait longer before retry
    finally:
        db.close()


@celery_app.task(bind=True, max_retries=2)
def schedule_approved_posts_task(self):
    """Celery task to move approved posts into scheduled state"""
    db = SessionLocal()
    try:
        logger.info("Running schedule_approved_posts_task")
        processor = ContentProcessor()
        processor.schedule_approved_posts(db)
        logger.info("schedule_approved_posts_task completed")
    except Exception as e:
        logger.error(f"schedule_approved_posts_task failed: {e}")
        raise self.retry(exc=e, countdown=120)
    finally:
        db.close()


@celery_app.task(bind=True)
def test_linkedin_connection_task(self):
    """Test LinkedIn connection"""
    try:
        publisher = LinkedInPublisher()
        success = publisher.test_connection()
        if success:
            logger.info("LinkedIn connection test successful")
            return {"status": "success", "message": "LinkedIn connection working"}
        else:
            logger.error("LinkedIn connection test failed")
            return {"status": "error", "message": "LinkedIn connection failed"}
    except Exception as e:
        logger.error(f"LinkedIn connection test error: {e}")
        return {"status": "error", "message": str(e)}
