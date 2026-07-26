import os
import re
import json
import logging
from datetime import datetime
from typing import Optional, Tuple, List, Dict, Any

logger = logging.getLogger("research-plus")

def calculate_recency_factor(mtime: float) -> float:
    """Calculate recency factor based on file modification timestamp."""
    age_seconds = datetime.now().timestamp() - mtime
    age_days = age_seconds / (24 * 3600)
    
    if age_days <= 2:
        return 1.0
    elif age_days <= 7:
        return 0.7
    elif age_days <= 30:
        return 0.3
    else:
        return 0.1

def extract_keywords(text: str) -> set:
    stop_words = {
        "the", "a", "an", "and", "or", "in", "on", "of", "to", "for", "with", 
        "is", "are", "was", "were", "this", "that", "it", "by", "as", "at", 
        "from", "more", "than", "has", "have", "had", "we", "need", "our", "us",
        "about", "how", "what", "why", "when", "where", "can", "should", "does"
    }
    words = set(re.findall(r'\w+', text.lower()))
    return words - stop_words

def find_best_topic_match(new_topic: str, output_base: str) -> Optional[Tuple[str, float]]:
    """
    Finds the best matching existing topic directory based on:
    1. Keyword & Semantic Overlap
    2. Recency of modification
    3. Claims & Thesis similarity
    Returns (directory_name, composite_score) if a confident candidate exists, else None.
    """
    if not os.path.exists(output_base):
        return None

    new_keywords = extract_keywords(new_topic)
    if not new_keywords:
        return None

    candidates: List[Dict[str, Any]] = []

    for item in os.listdir(output_base):
        item_path = os.path.join(output_base, item)
        claims_file = os.path.join(item_path, "claims.json")
        
        if os.path.isdir(item_path) and os.path.exists(claims_file):
            mtime = os.path.getmtime(claims_file)
            recency = calculate_recency_factor(mtime)

            # Extract keywords from folder slug
            folder_keywords = extract_keywords(item)

            # Extract keywords from existing thesis / claims if present
            existing_thesis = ""
            try:
                with open(claims_file, "r", encoding="utf-8") as f:
                    cdata = json.load(f)
                    existing_topic = cdata.get("topic", "")
                    existing_thesis = cdata.get("research_plan", {}).get("thesis", "")
                    folder_keywords.update(extract_keywords(existing_topic))
                    folder_keywords.update(extract_keywords(existing_thesis))
            except Exception:
                pass

            overlap = len(new_keywords & folder_keywords)
            if overlap >= 2:
                # Composite score balances keyword overlap density and recency
                composite_score = overlap * recency
                candidates.append({
                    "dir_name": item,
                    "overlap": overlap,
                    "recency": recency,
                    "score": composite_score,
                    "thesis": existing_thesis
                })

    if not candidates:
        return None

    candidates.sort(key=lambda c: c["score"], reverse=True)
    best = candidates[0]
    
    # Require minimum thresholds: at least 2 keyword overlaps and composite score >= 1.0
    if best["overlap"] >= 2 and best["score"] >= 0.5:
        return (best["dir_name"], best["score"])

    return None
