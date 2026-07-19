import json
import logging
from src.agents.base import BaseAgent, QuotaExceededError
from src.retrieval import fetch_url
from src.claim_store import ClaimStore
from src.run_logger import RunLogger
from src.cache import CacheManager
from src.mcp_client import McpClientManager

logger = logging.getLogger("research-plus")

class SkepticAgent(BaseAgent):
    def __init__(self, prompt_template_path: str = "config/prompts/skeptic.md"):
        with open(prompt_template_path, "r", encoding="utf-8") as f:
            template = f.read()
        from datetime import datetime
        current_date_str = datetime.now().strftime("%Y-%m-%d")
        self.system_prompt_template = template.replace("[CURRENT_DATE]", current_date_str)
        super().__init__(system_instructions=self.system_prompt_template)

    async def run(self, claim_store: ClaimStore, mcp_client: McpClientManager, 
                  cache_manager: CacheManager, run_logger: RunLogger):
        
        agent_name = "skeptic"
        run_logger.start_stage(agent_name)
        
        plan = claim_store.data["research_plan"]
        from datetime import datetime
        current_year = datetime.now().year
        query_prompt = (
            f"The current year is {current_year}. Based on the following research plan, generate 3 to 5 highly specific search queries "
            f"to find contrary evidence, risks, limitations, or anti-thesis support. Ensure the queries prioritize the most timely, up-to-date information and "
            f"tools as of {current_year} (e.g., search for modern solutions and avoid outdated contexts unless specified).\n"
            f"Thesis: {plan['thesis']}\n"
            f"Skeptic Directive: {plan['skeptic_directive']}\n"
            f"Sub-questions:\n" + "\n".join(plan["sub_questions"]) + "\n"
            f"Return ONLY a JSON list of query strings. Do not include markdown code block formatting."
        )
        
        queries_str = await self.generate(query_prompt)
        from src.agents.base import extract_json
        try:
            queries = extract_json(queries_str)
            if not isinstance(queries, list):
                queries = [str(queries)]
        except Exception:
            logger.warning(f"Failed to parse queries: {queries_str}. Using fallback queries.")
            queries = [plan["thesis"], plan["skeptic_directive"]]

        queries = queries[:5]
        run_logger.info(agent_name, f"Generated queries: {queries}")

        sources_attempted = 0
        sources_succeeded = 0
        sources_failed = 0
        claims_extracted = 0
        total_tokens_in = self.last_run_prompt_tokens
        total_tokens_out = self.last_run_candidate_tokens

        urls_to_fetch = []
        for q in queries:
            run_logger.info(agent_name, f"Searching for query: {q}")
            results = await mcp_client.brave_search(q)
            for r in results:
                url = r.get("url")
                if url and url not in [u["url"] for u in urls_to_fetch]:
                    urls_to_fetch.append({
                        "url": url,
                        "title": r.get("title", ""),
                        "snippet": r.get("description", "")
                    })

        urls_to_fetch = urls_to_fetch[:5]

        for item in urls_to_fetch:
            url = item["url"]
            title = item["title"]
            snippet = item["snippet"]
            
            run_logger.info(agent_name, f"Fetching URL: {url}")
            sources_attempted += 1
            
            retrieved = fetch_url(url, use_cache=True, fallback_snippet=snippet, cache_manager=cache_manager)
            if retrieved["success"]:
                sources_succeeded += 1
                if retrieved["source"] == "cache":
                    run_logger.record_cache_hit()
                else:
                    run_logger.record_cache_miss()
            else:
                sources_failed += 1
                claim_store.add_inaccessible_source(
                    url=url,
                    reason=retrieved.get("reason", "unknown"),
                    fallback_used="search_snippet",
                    snippet=snippet
                )
            
            content_text = retrieved["content"]
            content_text = content_text[:8000]
            
            agent_instructions = self.system_prompt_template.format(
                web_content=content_text,
                thesis=plan["thesis"],
                directive=plan["skeptic_directive"]
            )
            
            self.config.system_instructions = agent_instructions
            
            claim_prompt = f"Analyze the text and extract all skeptic/counter-claims."
            try:
                claims_json_str = await self.generate(claim_prompt)
            except QuotaExceededError as qe:
                logger.warning(f"[skeptic] Quota exceeded extracting claims from {url}: {qe}. Stopping URL loop.")
                sources_failed += 1
                claim_store.add_inaccessible_source(
                    url=url,
                    reason=f"quota_exceeded: {qe}",
                    fallback_used="none",
                    snippet=snippet
                )
                break
            
            total_tokens_in += self.last_run_prompt_tokens
            total_tokens_out += self.last_run_candidate_tokens
            
            from src.agents.base import extract_json
            try:
                extracted = extract_json(claims_json_str)
                if isinstance(extracted, list):
                    for c in extracted:
                        claim_store.add_claim(
                            text=c.get("text", ""),
                            source_url=url,
                            source_title=title,
                            source_tier=int(c.get("source_tier", 2)),
                            as_of_date=c.get("as_of_date", ""),
                            submitted_by=agent_name,
                            claim_type=c.get("claim_type", "qualitative")
                        )
                        claims_extracted += 1
            except Exception as e:
                logger.warning(f"Failed to parse claims from {url}: {str(e)}")

        run_logger.end_stage(
            agent_name=agent_name,
            status="completed",
            tokens_in=total_tokens_in,
            tokens_out=total_tokens_out,
            sources_attempted=sources_attempted,
            sources_succeeded=sources_succeeded,
            sources_failed=sources_failed,
            claims_extracted=claims_extracted
        )
