import os
import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional

class JsonFormatter(logging.Formatter):
    def format(self, record):
        log_record = {
            "timestamp": datetime.now().isoformat(),
            "level": record.levelname,
            "agent": getattr(record, "agent", "system"),
            "message": record.getMessage()
        }
        return json.dumps(log_record, ensure_ascii=False)

class StreamFormatter(logging.Formatter):
    def format(self, record):
        if not hasattr(record, "agent"):
            record.agent = "system"
        return super().format(record)

class RunLogger:
    def __init__(self, output_dir: str, run_id: str, topic: str, global_token_limit: int):
        self.output_dir = output_dir
        self.run_id = run_id
        self.topic = topic
        self.global_token_limit = global_token_limit
        
        os.makedirs(output_dir, exist_ok=True)
        
        self.log_filepath = os.path.join(output_dir, "run.log")
        self.logger = logging.getLogger(run_id)
        self.logger.setLevel(logging.INFO)
        
        if not self.logger.handlers:
            file_handler = logging.FileHandler(self.log_filepath, encoding="utf-8")
            file_handler.setFormatter(JsonFormatter())
            self.logger.addHandler(file_handler)
            
            stream_handler = logging.StreamHandler()
            stream_formatter = StreamFormatter("[%(levelname)s] (%(agent)s) %(message)s")
            stream_handler.setFormatter(stream_formatter)
            self.logger.addHandler(stream_handler)

        self.run_log_data = {
            "run_id": run_id,
            "topic": topic,
            "started_at": datetime.now().isoformat(),
            "completed_at": None,
            "status": "running",
            "stages": [],
            "totals": {
                "duration_seconds": 0,
                "total_tokens_in": 0,
                "total_tokens_out": 0,
                "total_tokens": 0,
                "budget_used_pct": 0.0,
                "total_claims": 0,
                "total_sources_attempted": 0,
                "total_sources_succeeded": 0,
                "source_success_rate_pct": 0.0
            },
            "cache_stats": {
                "hits": 0,
                "misses": 0,
                "oldest_hit_age_days": 0
            }
        }
        
        # Load existing run_log.json if present (useful for rewrite/restart modes)
        run_log_path = os.path.join(output_dir, "run_log.json")
        if os.path.exists(run_log_path):
            try:
                with open(run_log_path, "r", encoding="utf-8") as f:
                    existing_data = json.load(f)
                    self.run_log_data.update(existing_data)
                    self.run_log_data["started_at"] = datetime.now().isoformat()
                    self.run_log_data["status"] = "running"
                    self.run_log_data["completed_at"] = None
            except Exception:
                pass
        
        self.current_stage = None
        self.stage_start_time = None

    def log(self, level: int, agent: str, message: str):
        self.logger.log(level, message, extra={"agent": agent})

    def info(self, agent: str, message: str):
        self.log(logging.INFO, agent, message)

    def warning(self, agent: str, message: str):
        self.log(logging.WARNING, agent, message)

    def error(self, agent: str, message: str):
        self.log(logging.ERROR, agent, message)

    def start_stage(self, agent_name: str):
        # Filter out existing stage log of this agent to avoid duplicates
        self.run_log_data["stages"] = [s for s in self.run_log_data["stages"] if s.get("agent") != agent_name]
        
        self.current_stage = {
            "agent": agent_name,
            "status": "running",
            "started_at": datetime.now().isoformat(),
            "completed_at": None,
            "duration_seconds": 0,
            "tokens_in": 0,
            "tokens_out": 0
        }
        if agent_name in ["proponent", "skeptic"]:
            self.current_stage.update({
                "sources_attempted": 0,
                "sources_succeeded": 0,
                "sources_failed": 0,
                "claims_extracted": 0
            })
        self.stage_start_time = datetime.now()
        self.info(agent_name, f"Stage {agent_name} started.")

    def end_stage(self, agent_name: str, status: str = "completed", **kwargs):
        if not self.current_stage or self.current_stage["agent"] != agent_name:
            return
        
        duration = int((datetime.now() - self.stage_start_time).total_seconds())
        self.current_stage["status"] = status
        self.current_stage["completed_at"] = datetime.now().isoformat()
        self.current_stage["duration_seconds"] = duration
        
        for key, value in kwargs.items():
            self.current_stage[key] = value

        self.run_log_data["stages"].append(self.current_stage)
        self.info(agent_name, f"Stage {agent_name} finished in {duration} seconds with status: {status}")
        self.current_stage = None
        self.stage_start_time = None
        self.save_run_log()

    def record_cache_hit(self):
        self.run_log_data["cache_stats"]["hits"] += 1
        self.save_run_log()

    def record_cache_miss(self):
        self.run_log_data["cache_stats"]["misses"] += 1
        self.save_run_log()

    def save_run_log(self):
        filepath = os.path.join(self.output_dir, "run_log.json")
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.run_log_data, f, indent=2, ensure_ascii=False)

    def finalize(self, status: str = "completed", claim_store: Any = None):
        self.run_log_data["status"] = status
        self.run_log_data["completed_at"] = datetime.now().isoformat()
        
        started = datetime.fromisoformat(self.run_log_data["started_at"])
        completed = datetime.fromisoformat(self.run_log_data["completed_at"])
        self.run_log_data["totals"]["duration_seconds"] = int((completed - started).total_seconds())
        
        total_tokens_in = sum(s.get("tokens_in", 0) for s in self.run_log_data["stages"])
        total_tokens_out = sum(s.get("tokens_out", 0) for s in self.run_log_data["stages"])
        total_tokens = total_tokens_in + total_tokens_out
        
        self.run_log_data["totals"]["total_tokens_in"] = total_tokens_in
        self.run_log_data["totals"]["total_tokens_out"] = total_tokens_out
        self.run_log_data["totals"]["total_tokens"] = total_tokens
        
        if self.global_token_limit > 0:
            self.run_log_data["totals"]["budget_used_pct"] = round((total_tokens / self.global_token_limit) * 100, 2)
        else:
            self.run_log_data["totals"]["budget_used_pct"] = 0.0

        total_sources_attempted = sum(s.get("sources_attempted", 0) for s in self.run_log_data["stages"])
        total_sources_succeeded = sum(s.get("sources_succeeded", 0) for s in self.run_log_data["stages"])
        total_claims = sum(s.get("claims_extracted", 0) for s in self.run_log_data["stages"])
        
        self.run_log_data["totals"]["total_sources_attempted"] = total_sources_attempted
        self.run_log_data["totals"]["total_sources_succeeded"] = total_sources_succeeded
        self.run_log_data["totals"]["total_claims"] = total_claims
        
        if total_sources_attempted > 0:
            self.run_log_data["totals"]["source_success_rate_pct"] = round((total_sources_succeeded / total_sources_attempted) * 100, 2)
        else:
            self.run_log_data["totals"]["source_success_rate_pct"] = 0.0

        self.save_run_log()
        self.print_cli_summary(claim_store)

    def print_cli_summary(self, claim_store: Any = None):
        print("\n" + "="*50)
        print("RESEARCH PLUS RUN SUMMARY")
        print("="*50)
        print(f"Run ID:        {self.run_id}")
        print(f"Topic:         {self.topic}")
        totals = self.run_log_data["totals"]
        print(f"Duration:      {totals['duration_seconds']} seconds")
        print(f"Total Tokens:  {totals['total_tokens']} (In: {totals['total_tokens_in']}, Out: {totals['total_tokens_out']})")
        print(f"Budget Used:   {totals['budget_used_pct']}% of {self.global_token_limit}")
        print(f"Cache Hits:    {self.run_log_data['cache_stats']['hits']}")
        print(f"Cache Misses:  {self.run_log_data['cache_stats']['misses']}")
        
        if claim_store and "claims" in claim_store.data:
            claims = claim_store.data["claims"]
            verification_counts = {}
            for claim in claims:
                status = claim.get("verification_status", "pending")
                verification_counts[status] = verification_counts.get(status, 0) + 1
            
            print("-"*50)
            print("Claims Summary:")
            print(f"  Total claims: {len(claims)}")
            for status, count in sorted(verification_counts.items()):
                print(f"  - {status}: {count}")
        print("="*50 + "\n")
