import asyncio
from playwright.async_api import async_playwright
from datetime import datetime
import json
import os
from typing import Optional
from app.config.settings import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

class LinkedInPublisher:
    def __init__(self):
        self.email = settings.LINKEDIN_EMAIL
        self.password = settings.LINKEDIN_PASSWORD
        self.storage_state_path = "linkedin_session.json"
    
    async def publish_post(self, post_text: str, max_retries: int = 3) -> bool:
        """Publish a post to LinkedIn using Playwright automation"""
        for attempt in range(max_retries):
            try:
                async with async_playwright() as p:
                    browser = await p.chromium.launch(headless=True)
                    
                    # Load existing session if available
                    context_options = {"viewport": {"width": 1280, "height": 720}}
                    if os.path.exists(self.storage_state_path):
                        context_options["storage_state"] = self.storage_state_path
                    
                    context = await browser.new_context(**context_options)
                    page = await context.new_page()
                    
                    # Navigate to LinkedIn
                    await page.goto("https://www.linkedin.com/feed/")
                    
                    # Check if we need to login
                    if await page.locator('input[name="session_key"]').count() > 0:
                        await self._login(page)
                    
                    # Wait for feed to load
                    await page.wait_for_selector('[data-test-id="post-compose-text-placeholder"]', timeout=10000)
                    
                    # Click on the post composer
                    await page.click('[data-test-id="post-compose-text-placeholder"]')
                    
                    # Wait for the post editor to open
                    await page.wait_for_selector('.ql-editor', timeout=5000)
                    
                    # Type the post content
                    await page.fill('.ql-editor', post_text)
                    
                    # Wait a bit for the text to be processed
                    await page.wait_for_timeout(2000)
                    
                    # Find and click the Post button
                    post_button = page.locator('[data-test-id="post-compose-publish-button"]')
                    await post_button.wait_for(state="visible", timeout=5000)
                    await post_button.click()
                    
                    # Wait for post to be published
                    await page.wait_for_timeout(3000)
                    
                    # Save session state
                    await context.storage_state(path=self.storage_state_path)
                    
                    await browser.close()
                    
                    logger.info("Successfully published LinkedIn post")
                    return True
                    
            except Exception as e:
                logger.error(f"Attempt {attempt + 1} failed to publish LinkedIn post: {e}")
                if attempt == max_retries - 1:
                    return False
                await asyncio.sleep(5)  # Wait before retry
                
        return False
    
    async def _login(self, page):
        """Login to LinkedIn"""
        try:
            # Fill email
            await page.fill('input[name="session_key"]', self.email)
            
            # Fill password
            await page.fill('input[name="session_password"]', self.password)
            
            # Click login
            await page.click('button[type="submit"]')
            
            # Wait for login to complete
            await page.wait_for_url("**/feed/**", timeout=30000)
            
            logger.info("Successfully logged into LinkedIn")
            
        except Exception as e:
            logger.error(f"Failed to login to LinkedIn: {e}")
            raise
    
    def test_connection(self) -> bool:
        """Test LinkedIn connection"""
        try:
            return asyncio.run(self._test_connection_async())
        except Exception as e:
            logger.error(f"LinkedIn connection test failed: {e}")
            return False
    
    async def _test_connection_async(self) -> bool:
        """Async test LinkedIn connection"""
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                
                context_options = {"viewport": {"width": 1280, "height": 720}}
                if os.path.exists(self.storage_state_path):
                    context_options["storage_state"] = self.storage_state_path
                
                context = await browser.new_context(**context_options)
                page = await context.new_page()
                
                await page.goto("https://www.linkedin.com/feed/")
                
                # Check if we're logged in
                if await page.locator('input[name="session_key"]').count() > 0:
                    await self._login(page)
                
                # Check if we can access the feed
                await page.wait_for_selector('[data-test-id="post-compose-text-placeholder"]', timeout=10000)
                
                await context.storage_state(path=self.storage_state_path)
                await browser.close()
                
                return True
                
        except Exception as e:
            logger.error(f"LinkedIn connection test error: {e}")
            return False