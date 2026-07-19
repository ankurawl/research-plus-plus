import os
import json
import hashlib
from datetime import datetime
from typing import Optional

class CacheManager:
    def __init__(self, directory: str = "cache/", enabled: bool = True):
        self.directory = directory
        self.enabled = enabled
        if self.enabled:
            os.makedirs(self.directory, exist_ok=True)

    def _get_hash_filename(self, key: str) -> str:
        sha = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return os.path.join(self.directory, f"{sha}.json")

    def get(self, key: str) -> Optional[str]:
        if not self.enabled:
            return None
        filename = self._get_hash_filename(key)
        if os.path.exists(filename):
            try:
                with open(filename, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data.get("content")
            except Exception:
                return None
        return None

    def set(self, key: str, content: str):
        if not self.enabled:
            return
        filename = self._get_hash_filename(key)
        data = {
            "url_or_query": key,
            "timestamp": datetime.now().isoformat(),
            "content": content
        }
        try:
            with open(filename, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass
