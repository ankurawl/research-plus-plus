import os
import logging
from src.agents.base import BaseAgent, QuotaExceededError
from src.claim_store import ClaimStore
from src.run_logger import RunLogger

logger = logging.getLogger("research-plus")

class WriterAgent(BaseAgent):
    def __init__(self, 
                 report_prompt_path: str = "config/prompts/writer_report.md",
                 blog_prompt_path: str = "config/prompts/writer_blog.md",
                 linkedin_prompt_path: str = "config/prompts/writer_linkedin.md",
                 writing_style_path: str = "config/writing-style.md"):
        
        from datetime import datetime
        current_date_str = datetime.now().strftime("%Y-%m-%d")
        
        with open(report_prompt_path, "r", encoding="utf-8") as f:
            self.report_template = f.read().replace("[CURRENT_DATE]", current_date_str)
        with open(blog_prompt_path, "r", encoding="utf-8") as f:
            self.blog_template = f.read().replace("[CURRENT_DATE]", current_date_str)
        with open(linkedin_prompt_path, "r", encoding="utf-8") as f:
            self.linkedin_template = f.read().replace("[CURRENT_DATE]", current_date_str)
            
        if os.path.exists(writing_style_path):
            with open(writing_style_path, "r", encoding="utf-8") as f:
                self.writing_style = f.read()
        else:
            self.writing_style = ""
            
        # Initialize base with report template as default system instructions
        super().__init__(system_instructions=self.report_template)

    async def run(self, claim_store: ClaimStore, output_dir: str, run_logger: RunLogger):
        agent_name = "writer"
        run_logger.start_stage(agent_name)
        
        plan = claim_store.data.get("research_plan", {})
        claims = claim_store.get_active_claims()
        core_thesis = claim_store.data.get("core_thesis") or plan.get("thesis", "")
        inaccessible = claim_store.data.get("inaccessible_sources", [])
        
        total_tokens_in = 0
        total_tokens_out = 0
        
        # 1. Generate detailed_report.md
        run_logger.info(agent_name, "Generating detailed_report.md")
        self.config.system_instructions = self.report_template.format(
            core_thesis=core_thesis,
            research_plan=plan,
            claims=claims,
            inaccessible_sources=inaccessible
        )
        try:
            report_text = await self.generate("Generate detailed_report.md now.")
            total_tokens_in += self.last_run_prompt_tokens
            total_tokens_out += self.last_run_candidate_tokens
        except QuotaExceededError as qe:
            run_logger.warning(agent_name, f"Quota exceeded generating report: {qe}")
            report_text = f"# Quota Exceeded\n\nReport generation was halted: {qe}\n"
        
        with open(os.path.join(output_dir, "detailed_report.md"), "w", encoding="utf-8") as f:
            f.write(report_text)
            
        # 2. Generate blogpost.md
        run_logger.info(agent_name, "Generating blogpost.md")
        self.config.system_instructions = self.blog_template.format(
            core_thesis=core_thesis,
            research_plan=plan,
            claims=claims,
            writing_style=self.writing_style
        )
        try:
            blog_text = await self.generate("Generate blogpost.md now.")
            total_tokens_in += self.last_run_prompt_tokens
            total_tokens_out += self.last_run_candidate_tokens
        except QuotaExceededError as qe:
            run_logger.warning(agent_name, f"Quota exceeded generating blog post: {qe}")
            blog_text = f"# Quota Exceeded\n\nBlog post generation was halted: {qe}\n"
        
        with open(os.path.join(output_dir, "blogpost.md"), "w", encoding="utf-8") as f:
            f.write(blog_text)
            
        # 3. Generate linkedin_post.md
        run_logger.info(agent_name, "Generating linkedin_post.md")
        self.config.system_instructions = self.linkedin_template.format(
            core_thesis=core_thesis,
            research_plan=plan,
            claims=claims,
            writing_style=self.writing_style
        )
        try:
            linkedin_text = await self.generate("Generate linkedin_post.md now.")
            total_tokens_in += self.last_run_prompt_tokens
            total_tokens_out += self.last_run_candidate_tokens
        except QuotaExceededError as qe:
            run_logger.warning(agent_name, f"Quota exceeded generating LinkedIn post: {qe}")
            linkedin_text = f"Quota Exceeded: LinkedIn post generation halted. {qe}\n"
        
        with open(os.path.join(output_dir, "linkedin_post.md"), "w", encoding="utf-8") as f:
            f.write(linkedin_text)
            
        run_logger.end_stage(
            agent_name=agent_name,
            status="completed",
            tokens_in=total_tokens_in,
            tokens_out=total_tokens_out
        )

    async def run_marketing_only(self, claim_store: ClaimStore, output_dir: str, run_logger: RunLogger):
        agent_name = "writer"
        run_logger.start_stage(agent_name)
        
        plan = claim_store.data.get("research_plan", {})
        claims = claim_store.get_active_claims()
        core_thesis = claim_store.data.get("core_thesis") or plan.get("thesis", "")
        
        total_tokens_in = 0
        total_tokens_out = 0
        
        # 1. Generate blogpost.md
        run_logger.info(agent_name, "Generating blogpost.md (marketing rewrite)")
        self.config.system_instructions = self.blog_template.format(
            core_thesis=core_thesis,
            research_plan=plan,
            claims=claims,
            writing_style=self.writing_style
        )
        try:
            blog_text = await self.generate("Generate blogpost.md now.")
            total_tokens_in += self.last_run_prompt_tokens
            total_tokens_out += self.last_run_candidate_tokens
        except QuotaExceededError as qe:
            run_logger.warning(agent_name, f"Quota exceeded generating blog post: {qe}")
            blog_text = f"# Quota Exceeded\n\nBlog post generation was halted: {qe}\n"
        
        with open(os.path.join(output_dir, "blogpost.md"), "w", encoding="utf-8") as f:
            f.write(blog_text)
            
        # 2. Generate linkedin_post.md
        run_logger.info(agent_name, "Generating linkedin_post.md (marketing rewrite)")
        self.config.system_instructions = self.linkedin_template.format(
            core_thesis=core_thesis,
            research_plan=plan,
            claims=claims,
            writing_style=self.writing_style
        )
        try:
            linkedin_text = await self.generate("Generate linkedin_post.md now.")
            total_tokens_in += self.last_run_prompt_tokens
            total_tokens_out += self.last_run_candidate_tokens
        except QuotaExceededError as qe:
            run_logger.warning(agent_name, f"Quota exceeded generating LinkedIn post: {qe}")
            linkedin_text = f"Quota Exceeded: LinkedIn post generation halted. {qe}\n"
        
        with open(os.path.join(output_dir, "linkedin_post.md"), "w", encoding="utf-8") as f:
            f.write(linkedin_text)
            
        run_logger.end_stage(
            agent_name=agent_name,
            status="completed",
            tokens_in=total_tokens_in,
            tokens_out=total_tokens_out
        )
