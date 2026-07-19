import os
import json
from src.agents.base import BaseAgent

class OrchestratorAgent(BaseAgent):
    def __init__(self, prompt_template_path: str = "config/prompts/orchestrator.md"):
        with open(prompt_template_path, "r", encoding="utf-8") as f:
            system_instructions = f.read()
        from datetime import datetime
        current_date_str = datetime.now().strftime("%Y-%m-%d")
        system_instructions = system_instructions.replace("[CURRENT_DATE]", current_date_str)
        super().__init__(system_instructions=system_instructions)

    async def run(self, topic: str) -> dict:
        prompt = f"Topic:\n{topic}"
        result_str = await self.generate(prompt)
        
        from src.agents.base import extract_json
        try:
            plan = extract_json(result_str)
            required_keys = ["thesis", "sub_questions", "scope", "proponent_directive", "skeptic_directive"]
            for k in required_keys:
                if k not in plan:
                    plan[k] = ""
            if not isinstance(plan["sub_questions"], list):
                plan["sub_questions"] = [str(plan["sub_questions"])]
            plan["sub_questions"] = plan["sub_questions"][:5]
            return plan
        except Exception as e:
            raise ValueError(f"Orchestrator failed to produce valid JSON: {str(e)}\nRaw output: {result_str}")
