import os
import httpx
import logging
from typing import Optional
from src.cache import CacheManager

logger = logging.getLogger("research-plus")

def fetch_url(url: str, use_cache: bool = True, fallback_snippet: str = "", cache_manager: Optional[CacheManager] = None) -> dict:
    if use_cache and cache_manager:
        cached = cache_manager.get(url)
        if cached:
            return {"content": cached, "success": True, "source": "cache"}

    jina_key = os.environ.get("JINA_API_KEY")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Accept": "text/plain"
    }
    if jina_key:
        headers["Authorization"] = f"Bearer {jina_key}"
    
    try:
        jina_url = f"https://r.jina.ai/{url}"
        response = httpx.get(jina_url, headers=headers, timeout=20.0)
        if response.status_code == 200:
            content = response.text
            if use_cache and cache_manager:
                cache_manager.set(url, content)
            return {"content": content, "success": True, "source": "jina"}
        elif response.status_code == 401:
            logger.warning(f"Jina Reader: 401 Unauthorized for {url}. Set JINA_API_KEY for full web extraction.")
            return {"content": fallback_snippet, "success": False, "source": "snippet", "reason": "jina_auth_required"}
        else:
            logger.warning(f"Jina Reader failed for {url} with status {response.status_code}")
            return {"content": fallback_snippet, "success": False, "source": "snippet", "reason": f"status {response.status_code}"}
    except Exception as e:
        logger.warning(f"Jina Reader timed out or failed for {url}: {str(e)}")
        return {"content": fallback_snippet, "success": False, "source": "snippet", "reason": str(e)}
