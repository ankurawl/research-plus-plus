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
    kw = extract_keywords("Quantum cryptography lattice algorithms in post-quantum security")
    assert "quantum" in kw
    assert "cryptography" in kw
    assert "lattice" in kw
    assert "algorithms" in kw
    assert "security" in kw
    assert "in" not in kw
    assert "the" not in kw
    assert "technology" not in kw
    assert "ai" not in kw

def test_find_best_topic_match(tmp_path):
    output_base = str(tmp_path)
    
    # Create recent topic folder
    recent_dir = os.path.join(output_base, "quantum-computing-cryptography-algorithms")
    os.makedirs(recent_dir, exist_ok=True)
    claims_file = os.path.join(recent_dir, "claims.json")
    with open(claims_file, "w") as f:
        json.dump({
            "topic": "Quantum computing cryptography algorithms",
            "research_plan": {"thesis": "Post-quantum cryptographic resilience and lattice methods"},
            "claims": []
        }, f)
    
    new_prompt = "Quantum computing cryptography algorithms: explore post-quantum lattice methods resilience"
    match = find_best_topic_match(new_prompt, output_base)
    
    assert match is not None
    matched_dir, score = match
    assert matched_dir == "quantum-computing-cryptography-algorithms"
    assert score > 0.5
