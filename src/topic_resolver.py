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
        "about", "how", "what", "why", "when", "where", "can", "should", "does",
        # Domain-generic stop words to prevent false positive collisions
        "ai", "technology", "technologies", "software", "system", "systems", 
        "industry", "data", "analysis", "report", "research", "new", "future", 
        "overview", "study", "impact", "trends", "development", "build"
    }
    words = set(re.findall(r'\w+', text.lower()))
    return words - stop_words

def find_best_topic_match(new_topic: str, output_base: str) -> Optional[Tuple[str, float]]:
    """
    Finds the best matching existing topic directory based on:
    1. Specific Keyword & Semantic Overlap (using Jaccard Similarity)
    2. Recency of modification
    3. Claims & Thesis similarity
    Returns (directory_name, composite_score) if a confident candidate exists, else None.
    """
    if not os.path.exists(output_base):
        return None

    new_keywords = extract_keywords(new_topic)
    if not new_keywords or len(new_keywords) < 2:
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

            intersection = new_keywords & folder_keywords
            union = new_keywords | folder_keywords
            jaccard = len(intersection) / len(union) if union else 0.0
            
            overlap_count = len(intersection)

            if overlap_count >= 3 and jaccard >= 0.35:
                # Composite score balances Jaccard similarity and recency
                composite_score = jaccard * 2.0 * recency
                candidates.append({
                    "dir_name": item,
                    "overlap": overlap_count,
                    "jaccard": jaccard,
                    "recency": recency,
                    "score": composite_score,
                    "thesis": existing_thesis
                })

    if not candidates:
        return None

    candidates.sort(key=lambda c: c["score"], reverse=True)
    best = candidates[0]
    
    # Require strict thresholds: at least 3 specific keyword overlaps and Jaccard >= 0.35
    if best["overlap"] >= 3 and best["jaccard"] >= 0.35 and best["score"] >= 0.5:
        return (best["dir_name"], best["score"])

    return None
