import os
import time
import json
import pytest
from src.topic_resolver import find_best_topic_match, calculate_recency_factor, extract_keywords

def test_recency_factor():
    now = time.time()
    assert calculate_recency_factor(now) == 1.0
    assert calculate_recency_factor(now - 3 * 86400) == 0.7
    assert calculate_recency_factor(now - 15 * 86400) == 0.3
    assert calculate_recency_factor(now - 40 * 86400) == 0.1

def test_extract_keywords():
    kw = extract_keywords("Technology industry build trap in generative AI")
    assert "technology" in kw
    assert "industry" in kw
    assert "build" in kw
    assert "trap" in kw
    assert "generative" in kw
    assert "in" not in kw
    assert "the" not in kw

def test_find_best_topic_match(tmp_path):
    output_base = str(tmp_path)
    
    # Create recent topic folder
    recent_dir = os.path.join(output_base, "technology-industry-has-grappled-with-the-build")
    os.makedirs(recent_dir, exist_ok=True)
    claims_file = os.path.join(recent_dir, "claims.json")
    with open(claims_file, "w") as f:
        json.dump({
            "topic": "Technology industry build trap",
            "research_plan": {"thesis": "The build trap in generative AI"},
            "claims": []
        }, f)
    
    new_prompt = "Technology industry build trap: explore AI coding assistants impact on senior vs junior developers"
    match = find_best_topic_match(new_prompt, output_base)
    
    assert match is not None
    matched_dir, score = match
    assert matched_dir == "technology-industry-has-grappled-with-the-build"
    assert score > 0.5
