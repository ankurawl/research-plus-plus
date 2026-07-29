import os
import sys
import yaml
import logging
import asyncio
from datetime import datetime
from src.claim_store import ClaimStore
from src.run_logger import RunLogger
from src.cache import CacheManager
from src.mcp_client import McpClientManager

# Import Agents
from src.agents.orchestrator import OrchestratorAgent
from src.agents.proponent import ProponentAgent
from src.agents.skeptic import SkepticAgent
from src.agents.data_verifier import DataVerifierAgent
from src.agents.writer import WriterAgent
from src.agents.image_generator import ImageGeneratorAgent

logger = logging.getLogger("research-plus")

def slugify(text: str) -> str:
    # simple helper to create slug from topic
    import re
    cleaned = re.sub(r'[^a-zA-Z0-9\s-]', '', text).lower()
    slug = re.sub(r'[\s-]+', '-', cleaned).strip('-')
    if len(slug) > 50:
        truncated = slug[:50]
        last_hyphen = truncated.rfind('-')
        if last_hyphen > 0:
            slug = truncated[:last_hyphen]
        else:
            slug = truncated.rstrip('-')
    return slug


class PipelineRunner:
    def __init__(self, topic: str = None, budget_limit: int = None, use_cache: bool = True):
        self.topic = topic
        
        # Load config/settings.yaml
        config_path = "config/settings.yaml"
        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                self.settings = yaml.safe_load(f) or {}
        else:
            self.settings = {}

        # Set budget limit
        self.budget_limit = budget_limit or self.settings.get("budget", {}).get("global_token_limit", 250000)
        
        # Set cache
        cache_enabled = self.settings.get("cache", {}).get("enabled", True) and use_cache
        cache_dir = self.settings.get("cache", {}).get("directory", "cache/")
        self.cache_manager = CacheManager(directory=cache_dir, enabled=cache_enabled)

        if topic:
            self.topic_slug = slugify(self.topic)
            output_base = os.getenv("RESEARCH_OUTPUT_DIR") or self.settings.get("output", {}).get("directory") or "output"
            os.makedirs(output_base, exist_ok=True)
            
            target_dir = os.path.join(output_base, self.topic_slug)

            # Multi-tier Smart Topic Detection (Keyword + Recency + Thesis/Claim Awareness)
            if not os.path.exists(target_dir):
                from src.topic_resolver import find_best_topic_match
                match = find_best_topic_match(self.topic, output_base)
                if match:
                    matched_dir, match_score = match
                    logger.info(f"Smart Topic Resolver: Matched prompt to candidate topic folder '{matched_dir}' (score: {match_score:.2f}).")
                    self.topic_slug = matched_dir
                    target_dir = os.path.join(output_base, self.topic_slug)

            self.output_dir = target_dir
            os.makedirs(self.output_dir, exist_ok=True)
            self.run_id = self.topic_slug

            # Initialize core data managers
            self.claim_store = ClaimStore(os.path.join(self.output_dir, "claims.json"))
            self.run_logger = RunLogger(self.output_dir, self.run_id, self.topic, self.budget_limit)
            self.mcp_client = McpClientManager(self.settings)
        else:
            self.output_dir = None
            self.claim_store = None
            self.run_logger = None
            self.mcp_client = None
        
        # Running token count
        self.total_tokens_consumed = 0
        self.stages_completed = []

    def get_stage_tokens(self) -> int:
        tokens = 0
        for stage in self.run_logger.run_log_data["stages"]:
            tokens += stage.get("tokens_in", 0) + stage.get("tokens_out", 0)
        if self.run_logger.current_stage:
            tokens += self.run_logger.current_stage.get("tokens_in", 0) + self.run_logger.current_stage.get("tokens_out", 0)
        return tokens

    async def handle_budget_exceeded(self, remaining_stages: list) -> bool:
        # Prints current status and prompts in terminal
        print("\n" + "!" * 50)
        print("TOKEN BUDGET EXCEEDED")
        print("!" * 50)
        print(f"Current Token Consumption: {self.total_tokens_consumed}")
        print(f"Token Budget Limit:        {self.budget_limit}")
        print(f"Completed Stages:          {self.stages_completed}")
        print(f"Remaining Stages:          {remaining_stages}")
        print("-" * 50)
        print("Please choose an option:")
        print("Option 1: Increase the token budget ceiling by a user-specified amount and resume.")
        print("Option 2: Terminate execution immediately, skip verification/skeptic and generate partial report.")
        print("-" * 50)

        # Non-blocking check for stdin interaction or interactive shell input
        loop = asyncio.get_event_loop()
        def get_input():
            return input("Enter Option (1 or 2): ").strip()
            
        try:
            choice = await loop.run_in_executor(None, get_input)
            if choice == "1":
                def get_amount():
                    return input("Enter additional budget tokens: ").strip()
                add_str = await loop.run_in_executor(None, get_amount)
                try:
                    add_tokens = int(add_str)
                    self.budget_limit += add_tokens
                    self.run_logger.global_token_limit = self.budget_limit
                    self.run_logger.info("system", f"Budget ceiling increased by {add_tokens} to {self.budget_limit}. Resuming pipeline.")
                    return True
                except Exception:
                    print("Invalid input. Defaulting to Option 2.")
            
            # Default to Option 2 (route directly to Writer)
            self.run_logger.warning("system", "Pipeline execution halted due to budget ceiling. Routing to Writer agent immediately.")
            return False
        except Exception as e:
            # Fallback if non-interactive environment
            self.run_logger.warning("system", f"Failed to get user budget input: {str(e)}. Defaulting to Option 2.")
            return False

    async def run(self):
        # List of stages in order
        all_stages = ["orchestrator", "proponent", "skeptic", "data_verifier", "writer"]
        
        # Synchronize core thesis and apply relevance gate to existing claims
        if self.claim_store and self.topic:
            self.claim_store.sync_thesis(self.topic)

        # 1. Orchestrator Stage
        current_index = 0
        orchestrator = OrchestratorAgent()
        existing_claims = self.claim_store.get_active_claims()
        if existing_claims:
            self.run_logger.info("system", f"Found {len(existing_claims)} active existing claims matching core thesis. Generating Delta Research Plan.")
        plan = await orchestrator.run(self.topic, existing_claims=existing_claims, core_thesis=self.topic)
        self.claim_store.initialize_or_update_run(self.run_id, self.topic, plan, core_thesis=self.topic)
        
        tokens_in = orchestrator.last_run_prompt_tokens
        tokens_out = orchestrator.last_run_candidate_tokens
        self.run_logger.start_stage("orchestrator")
        self.run_logger.end_stage("orchestrator", tokens_in=tokens_in, tokens_out=tokens_out)
        
        self.stages_completed.append("orchestrator")
        self.total_tokens_consumed = self.get_stage_tokens()
        
        # Check budget
        if self.total_tokens_consumed >= self.budget_limit:
            resume = await self.handle_budget_exceeded(all_stages[1:])
            if not resume:
                await self.run_writer()
                self.run_logger.finalize("budget_exceeded_halted", self.claim_store)
                return

        # 2. Proponent Stage
        self.run_logger.info("system", "Starting proponent agent.")
        proponent = ProponentAgent()
        await proponent.run(self.claim_store, self.mcp_client, self.cache_manager, self.run_logger)
        
        self.stages_completed.append("proponent")
        self.total_tokens_consumed = self.get_stage_tokens()
        
        # Check budget
        if self.total_tokens_consumed >= self.budget_limit:
            resume = await self.handle_budget_exceeded(all_stages[2:])
            if not resume:
                await self.run_writer()
                self.run_logger.finalize("budget_exceeded_halted", self.claim_store)
                return

        # 3. Skeptic Stage
        self.run_logger.info("system", "Starting skeptic agent.")
        skeptic = SkepticAgent()
        await skeptic.run(self.claim_store, self.mcp_client, self.cache_manager, self.run_logger)
        
        self.stages_completed.append("skeptic")
        self.total_tokens_consumed = self.get_stage_tokens()
        
        # Check budget
        if self.total_tokens_consumed >= self.budget_limit:
            resume = await self.handle_budget_exceeded(all_stages[3:])
            if not resume:
                await self.run_writer()
                self.run_logger.finalize("budget_exceeded_halted", self.claim_store)
                return

        # 4. Data Verifier Stage
        self.run_logger.info("system", "Starting data verifier agent.")
        verifier = DataVerifierAgent()
        await verifier.run(self.claim_store, self.mcp_client, self.run_logger)
        
        self.stages_completed.append("data_verifier")
        self.total_tokens_consumed = self.get_stage_tokens()
        
        # Check budget
        if self.total_tokens_consumed >= self.budget_limit:
            resume = await self.handle_budget_exceeded(all_stages[4:])
            if not resume:
                await self.run_writer()
                self.run_logger.finalize("budget_exceeded_halted", self.claim_store)
                return

        # 5. Writer Stage
        await self.run_writer()
        self.stages_completed.append("writer")
        
        self.run_logger.finalize("completed", self.claim_store)

    async def generate_image_options(self, output_dir: Optional[str] = None) -> List[dict]:
        target_dir = output_dir or self.output_dir
        if not target_dir or not os.path.exists(target_dir):
            raise FileNotFoundError(f"Target output directory '{target_dir}' does not exist.")

        blog_path = os.path.join(target_dir, "blogpost.md")
        blog_content = ""
        if os.path.exists(blog_path):
            with open(blog_path, "r", encoding="utf-8") as f:
                blog_content = f.read()

        agent = ImageGeneratorAgent()
        topic = self.topic or "Software Engineering and Build vs Buy"
        concepts = await agent.create_image_prompts(topic, blog_content)
        return concepts

    @staticmethod
    def approve_blog_image(output_dir: str, selected_image: str) -> str:
        return ImageGeneratorAgent.attach_approved_image(output_dir, selected_image)


    async def run_writer(self):
        self.run_logger.info("system", "Starting writer agent.")
        writer = WriterAgent()
        await writer.run(self.claim_store, self.output_dir, self.run_logger)

    async def rewrite_marketing_posts(self, output_dir: str):
        # 1. Verify directory and claims.json exist
        claims_path = os.path.join(output_dir, "claims.json")
        if not os.path.exists(claims_path):
            raise FileNotFoundError(f"No claims.json found in {output_dir}")
            
        # 2. Load the claims
        self.output_dir = output_dir
        self.claim_store = ClaimStore(claims_path)
        self.run_id = self.claim_store.data.get("run_id", "restored-run")
        self.topic = self.claim_store.data.get("topic", "restored-topic")
        
        # 3. Setup run logger pointing to the same folder
        self.run_logger = RunLogger(self.output_dir, self.run_id, self.topic, self.budget_limit)
        
        # 4. Run ONLY the writer stage for blog and LinkedIn
        self.run_logger.info("system", f"Starting rewrite of blog and LinkedIn posts for run: {self.run_id}")
        writer = WriterAgent()
        await writer.run_marketing_only(self.claim_store, self.output_dir, self.run_logger)
        
        self.run_logger.finalize("completed", self.claim_store)
