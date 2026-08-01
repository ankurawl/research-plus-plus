import asyncio
import logging
import os
import re
import subprocess
from google.antigravity import Agent, LocalAgentConfig, CapabilitiesConfig

logger = logging.getLogger("research-plus")

class QuotaExceededError(RuntimeError):
    """Raised when the agy CLI reports a quota limit has been reached."""
    pass

def extract_json(text: str):
    import json
    text = text.strip()
    
    # Try parsing directly first
    try:
        return json.loads(text)
    except Exception:
        pass
        
    # Look for markdown code block
    import re
    match = re.search(r'```(?:json)?\s*(.*?)\s*```', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except Exception:
            pass

    # Find first '[' and last ']'
    start_list = text.find('[')
    end_list = text.rfind(']')
    # Find first '{' and last '}'
    start_dict = text.find('{')
    end_dict = text.rfind('}')
    
    # Try parsing array first if it starts before object
    if start_list != -1 and (start_dict == -1 or start_list < start_dict):
        if end_list != -1:
            try:
                return json.loads(text[start_list:end_list+1])
            except Exception:
                pass
                
    if start_dict != -1 and end_dict != -1:
        try:
            return json.loads(text[start_dict:end_dict+1])
        except Exception:
            pass
            
    if start_list != -1 and end_list != -1:
        try:
            return json.loads(text[start_list:end_list+1])
        except Exception:
            pass
            
    # Try cleaning prefix/suffix manually as a last resort
    cleaned = text
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:]
    if cleaned.startswith("```"):
        cleaned = cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    cleaned = cleaned.strip()
    try:
        return json.loads(cleaned)
    except Exception:
        pass
        
    raise ValueError(f"Could not extract valid JSON from text: {text[:200]}...")

class BaseAgent:
    def __init__(self, system_instructions: str, write_access: bool = False):
        self.system_instructions = system_instructions
        self.config = LocalAgentConfig(
            system_instructions=system_instructions,
            capabilities=CapabilitiesConfig(
                read_files=True,
                write_files=write_access
            )
        )
        self.last_run_prompt_tokens = 0
        self.last_run_candidate_tokens = 0

    async def generate(self, prompt: str) -> str:
        if os.environ.get("MOCK_MODE") == "true":
            return await self._generate_mock(prompt)
            
        try:
            async with Agent(self.config) as agent:
                response = await agent.chat(prompt)
                full_text = ""
                async for token in response:
                    full_text += token
                
                if hasattr(response, "usage_metadata") and response.usage_metadata:
                    self.last_run_prompt_tokens = getattr(response.usage_metadata, "prompt_token_count", 0)
                    self.last_run_candidate_tokens = getattr(response.usage_metadata, "candidates_token_count", 0)
                
                return full_text
        except Exception as e:
            # Fallback to agy CLI print mode
            full_prompt = f"System Instructions:\n{self.config.system_instructions}\n\nUser Prompt:\n{prompt}"
            
            import tempfile
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".txt", delete=False) as tf:
                tf.write(full_prompt)
                temp_prompt_path = tf.name

            try:
                max_retries = 3
                stderr_text = ""
                for attempt in range(max_retries):
                    proc = await asyncio.create_subprocess_exec(
                        "agy", "--dangerously-skip-permissions", "--print", f"@{temp_prompt_path}",
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE
                    )
                    stdout, stderr = await proc.communicate()
                    stderr_text = stderr.decode("utf-8").strip()
                    stdout_text = stdout.decode("utf-8").strip()
                    
                    logger.info(f"Fallback agy (attempt {attempt+1}/{max_retries}) exit code: {proc.returncode}, stdout: {len(stdout_text)} bytes, stderr: {stderr_text}")
                    
                    if proc.returncode == 0:
                        result_text = stdout_text
                        # Mock token usage stats for fallback
                        self.last_run_prompt_tokens = len(full_prompt) // 4
                        self.last_run_candidate_tokens = len(result_text) // 4
                        return result_text
                    
                    # Check if this is a quota error — parse out reset time if present
                    if "quota" in stderr_text.lower() or "Individual quota reached" in stderr_text:
                        reset_match = re.search(r"Resets in (\S+)", stderr_text)
                        reset_str = reset_match.group(1) if reset_match else "unknown"
                        raise QuotaExceededError(
                            f"AGY quota limit reached. Resets in {reset_str}."
                        ) from e
                    
                    # If timeout or transient error, wait and retry
                    if attempt < max_retries - 1:
                        logger.warning(f"Fallback agy failed with code {proc.returncode}, error: {stderr_text}. Retrying in 5 seconds...")
                        await asyncio.sleep(5)
                        continue
                
                raise RuntimeError(
                    f"Agent generation failed after {max_retries} attempts: {str(e)}. Last fallback stderr: {stderr_text}"
                ) from e
            finally:
                if os.path.exists(temp_prompt_path):
                    try:
                        os.remove(temp_prompt_path)
                    except Exception:
                        pass

    async def _generate_mock(self, prompt: str) -> str:
        import json
        import os
        mock_file = "config/mock_responses.json"
        if not os.path.exists(mock_file):
            raise FileNotFoundError(f"Mock responses file not found at {mock_file}")
            
        with open(mock_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        class_name = self.__class__.__name__
        
        if class_name == "OrchestratorAgent":
            res = json.dumps(data["orchestrator_plan"])
        elif class_name == "ProponentAgent":
            if "generate 3 to 5 highly specific search queries" in prompt:
                res = data["proponent_queries"]
            else:
                if not hasattr(self, "_claim_index"):
                    self._claim_index = 0
                claims = data["proponent_claims"]
                extracted = claims[self._claim_index : self._claim_index + 2]
                self._claim_index = (self._claim_index + 2) % len(claims)
                res = json.dumps(extracted)
        elif class_name == "SkepticAgent":
            if "generate 3 to 5 highly specific search queries" in prompt:
                res = data["skeptic_queries"]
            else:
                if not hasattr(self, "_claim_index"):
                    self._claim_index = 0
                claims = data["skeptic_claims"]
                extracted = claims[self._claim_index : self._claim_index + 2]
                self._claim_index = (self._claim_index + 2) % len(claims)
                res = json.dumps(extracted)
        elif class_name == "WriterAgent":
            if "detailed_report.md" in prompt:
                res = data["writer_report"]
            elif "blogpost.md" in prompt:
                res = data["writer_blog"]
            elif "linkedin_post.md" in prompt:
                res = data["writer_linkedin"]
            else:
                res = "Mock Writer Response"
        else:
            res = "Mock BaseAgent Response"
            
        self.last_run_prompt_tokens = len(prompt) // 4 + 100
        self.last_run_candidate_tokens = len(res) // 4 + 100
        return res

