import requests
import json
import re
from typing import Optional
from app.config.settings import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

class OllamaLLMService:
    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_MODEL
    
    def generate_linkedin_post(self, title: str, content: str, source_url: str) -> Optional[str]:
        """Generate a LinkedIn post using Ollama"""
        try:
            prompt = self._create_prompt(title, content, source_url)
            
            response = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.7,
                        "max_tokens": 200,
                        "top_p": 0.9
                    }
                },
                timeout=60
            )
            
            response.raise_for_status()
            result = response.json()
            
            raw_text = result.get('response', '').strip()
            cleaned_text = self._clean_llm_output(raw_text)
            
            # Ensure exactly 3 sentences and add source URL
            post_text = self._format_post(cleaned_text, source_url)
            
            return post_text
            
        except Exception as e:
            logger.error(f"Error generating LinkedIn post: {e}")
            return None
    
    def _create_prompt(self, title: str, content: str, source_url: str) -> str:
        """Create a structured prompt for the LLM"""
        return f"""
You are a LinkedIn content creator specializing in Generative AI and Large Language Models. 

Create a LinkedIn post based on this article:

Title: {title}
Content: {content[:1500]}

Requirements:
- Write exactly THREE sentences
- Use an educative and conversational tone
- Avoid heavy English or overly formal language
- Make it engaging for AI professionals and enthusiasts
- NO hashtags, emojis, or bullet points
- Focus on the key insights or implications
- Keep it concise and readable

Write only the three sentences, nothing else.
"""
    
    def _clean_llm_output(self, text: str) -> str:
        """Remove <think> or reasoning traces from LLM output"""
        # Remove <think>...</think> blocks
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
        # Remove stray 'Sure, here’s...' style prefixes
        text = re.sub(r"(?i)(^sure.*?:|^here.*?:)", "", text).strip()
        return text
    
    def _format_post(self, generated_text: str, source_url: str) -> str:
        """Format the generated text into exactly 3 sentences with source URL"""
        sentences = [s.strip() for s in generated_text.split('.') if s.strip()]
        
        if len(sentences) < 3:
            sentences = [s.strip() for s in generated_text.replace('!', '.').replace('?', '.').split('.') if s.strip()]
        
        sentences = sentences[:3]
        while len(sentences) < 3:
            sentences.append("This development highlights the rapid advancement in AI technology")
        
        post_text = '. '.join(sentences) + '.'
        post_text += f"\n\nSource: {source_url}"
        
        return post_text
    
    def check_model_availability(self) -> bool:
        """Check if Ollama model is available"""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=10)
            response.raise_for_status()
            
            models = response.json().get('models', [])
            return any(model.get('name', '').startswith(self.model.split(':')[0]) for model in models)
            
        except Exception as e:
            logger.error(f"Error checking Ollama model availability: {e}")
            return False
