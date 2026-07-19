import os
import json
from datetime import datetime
from typing import Dict, List, Any, Optional

class ClaimStore:
    def __init__(self, filepath: str):
        self.filepath = filepath
        self.data = {
            "run_id": "",
            "topic": "",
            "research_plan": {},
            "created_at": "",
            "claims": [],
            "inaccessible_sources": []
        }
        if os.path.exists(filepath):
            self.load()

    def load(self):
        with open(self.filepath, "r", encoding="utf-8") as f:
            self.data = json.load(f)

    def save(self):
        if self.filepath:
            os.makedirs(os.path.dirname(self.filepath), exist_ok=True)
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)

    def initialize_run(self, run_id: str, topic: str, research_plan: Dict[str, Any]):
        self.data["run_id"] = run_id
        self.data["topic"] = topic
        self.data["research_plan"] = research_plan
        self.data["created_at"] = datetime.now().isoformat()
        self.data["claims"] = []
        self.data["inaccessible_sources"] = []
        self.save()

    def add_claim(self, text: str, source_url: str, source_title: str, source_tier: int, 
                  as_of_date: str, submitted_by: str, claim_type: str) -> str:
        assert submitted_by in ["proponent", "skeptic"], f"Invalid submitted_by: {submitted_by}"
        assert claim_type in ["quantitative", "qualitative"], f"Invalid claim_type: {claim_type}"
        
        from src.source_tier import determine_source_tier
        source_tier = determine_source_tier(source_url, source_tier)
        assert source_tier in [1, 2, 3], f"Invalid source_tier: {source_tier}"
        
        claim_id = f"claim-{len(self.data['claims']) + 1:03d}"
        claim = {
            "id": claim_id,
            "text": text,
            "source_url": source_url,
            "source_title": source_title,
            "source_tier": source_tier,
            "as_of_date": as_of_date,
            "submitted_by": submitted_by,
            "claim_type": claim_type,
            "verification_status": "pending",
            "verifier_note": None,
            "authoritative_value": None
        }
        self.data["claims"].append(claim)
        self.save()
        return claim_id

    def update_verification(self, claim_id: str, status: str, note: Optional[str] = None, 
                            authoritative_value: Optional[Any] = None) -> bool:
        assert status in ["verified", "corrected", "unverifiable", "contradicted", "pending"], \
            f"Invalid verification status: {status}"
        for claim in self.data["claims"]:
            if claim["id"] == claim_id:
                claim["verification_status"] = status
                claim["verifier_note"] = note
                claim["authoritative_value"] = authoritative_value
                self.save()
                return True
        return False

    def add_inaccessible_source(self, url: str, reason: str, fallback_used: str, snippet: str):
        source = {
            "url": url,
            "reason": reason,
            "fallback_used": fallback_used,
            "snippet": snippet
        }
        self.data["inaccessible_sources"].append(source)
        self.save()
