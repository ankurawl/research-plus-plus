import json
import logging
from src.agents.base import BaseAgent
from src.claim_store import ClaimStore
from src.run_logger import RunLogger
from src.mcp_client import McpClientManager

logger = logging.getLogger("research-plus")

class DataVerifierAgent(BaseAgent):
    def __init__(self, prompt_template_path: str = "config/prompts/data_verifier.md"):
        with open(prompt_template_path, "r", encoding="utf-8") as f:
            template = f.read()
        from datetime import datetime
        current_date_str = datetime.now().strftime("%Y-%m-%d")
        self.system_prompt_template = template.replace("[CURRENT_DATE]", current_date_str)
        super().__init__(system_instructions=self.system_prompt_template)

    async def run(self, claim_store: ClaimStore, mcp_client: McpClientManager, run_logger: RunLogger):
        agent_name = "data_verifier"
        run_logger.start_stage(agent_name)
        
        claims = claim_store.data.get("claims", [])
        total_tokens_in = 0
        total_tokens_out = 0
        
        for claim in claims:
            claim_id = claim["id"]
            claim_text = claim["text"]
            claim_type = claim.get("claim_type", "qualitative")
            
            if claim_type == "qualitative":
                claim_store.update_verification(
                    claim_id=claim_id,
                    status="unverifiable",
                    note="Qualitative claims are marked unverifiable in Phase 1.",
                    authoritative_value=None
                )
                continue
            
            # Quantitative claim: attempt verification
            run_logger.info(agent_name, f"Verifying quantitative claim {claim_id}: {claim_text}")
            
            retrieved_data = None
            source_url = claim.get("source_url", "").lower()
            
            # Decide which server to query
            is_macro = any(kw in claim_text.lower() or kw in source_url for kw in ["gdp", "cpi", "inflation", "unemployment", "interest rate", "fred"])
            
            try:
                if is_macro:
                    res = await mcp_client.verify_fred_claim(claim_text)
                else:
                    res = await mcp_client.verify_yahoo_finance_claim(claim_text)
                
                # Check if we got back valid data
                if res and res.get("status") != "unverifiable":
                    retrieved_data = res.get("data")
            except Exception as e:
                logger.warning(f"Error fetching data for claim {claim_id}: {str(e)}")
            
            if not retrieved_data:
                # Degradation policy: mark unverifiable if MCP fails
                claim_store.update_verification(
                    claim_id=claim_id,
                    status="unverifiable",
                    note="Could not locate authoritative series in FRED or Yahoo Finance.",
                    authoritative_value=None
                )
                continue
                
            # Perform LLM call to verify
            agent_instructions = self.system_prompt_template.format(
                claim_text=claim_text,
                retrieved_data=json.dumps(retrieved_data, indent=2)
            )
            
            self.config.system_instructions = agent_instructions
            
            verify_prompt = "Perform verification on the claim."
            verify_result = await self.generate(verify_prompt)
            
            total_tokens_in += self.last_run_prompt_tokens
            total_tokens_out += self.last_run_candidate_tokens
            
            from src.agents.base import extract_json
            try:
                verify_json = extract_json(verify_result)
                claim_store.update_verification(
                    claim_id=claim_id,
                    status=verify_json.get("verification_status", "unverifiable"),
                    note=verify_json.get("verifier_note", ""),
                    authoritative_value=verify_json.get("authoritative_value", None)
                )
            except Exception as e:
                logger.warning(f"Failed to parse verifier response for claim {claim_id}: {str(e)}")
                claim_store.update_verification(
                    claim_id=claim_id,
                    status="unverifiable",
                    note="Failed to parse model verification response.",
                    authoritative_value=None
                )

        run_logger.end_stage(
            agent_name=agent_name,
            status="completed",
            tokens_in=total_tokens_in,
            tokens_out=total_tokens_out
        )
