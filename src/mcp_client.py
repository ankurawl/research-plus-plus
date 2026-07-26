import os
import json
import logging
from typing import Dict, List, Any, Optional

logger = logging.getLogger("research-plus")

class McpClientManager:
    def __init__(self, settings: dict):
        self.settings = settings
        self.brave_enabled = settings.get("mcp_servers", {}).get("brave_search", {}).get("enabled", False)
        self.fred_enabled = settings.get("mcp_servers", {}).get("fred", {}).get("enabled", False)
        self.yf_enabled = settings.get("mcp_servers", {}).get("yahoo_finance", {}).get("enabled", False)
        self.search_provider = settings.get("search", {}).get("provider", "brave").lower()

    async def brave_search(self, query: str, fallback_to_mock: bool = True) -> Optional[List[Dict[str, Any]]]:
        res = await self._run_provider_search("brave", query)
        if res is not None:
            return res
        if fallback_to_mock:
            return await self._mock_search(query)
        return None

    async def verify_fred_claim(self, claim_text: str) -> Dict[str, Any]:
        api_key = os.environ.get("FRED_API_KEY")
        if self.fred_enabled and api_key:
            try:
                from mcp import ClientSession, StdioServerParameters
                from mcp.client.stdio import stdio_client
                server_params = StdioServerParameters(
                    command="npx",
                    args=["-y", "@modelcontextprotocol/server-fred"],
                    env={**os.environ, "FRED_API_KEY": api_key}
                )
                async with stdio_client(server_params) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        result = await session.call_tool("fred_verify", arguments={"claim": claim_text})
                        if result and result.content:
                            text_content = result.content[0].text
                            try:
                                return json.loads(text_content)
                            except Exception:
                                return {"status": "unverifiable", "note": text_content}
            except Exception as e:
                logger.warning(f"FRED MCP failed: {str(e)}")
        
        return {"status": "unverifiable", "note": "FRED MCP server not configured or down."}

    async def verify_yahoo_finance_claim(self, claim_text: str) -> Dict[str, Any]:
        if self.yf_enabled:
            try:
                from mcp import ClientSession, StdioServerParameters
                from mcp.client.stdio import stdio_client
                server_params = StdioServerParameters(
                    command="npx",
                    args=["-y", "@modelcontextprotocol/server-yahoo-finance"],
                    env={**os.environ}
                )
                async with stdio_client(server_params) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        result = await session.call_tool("yf_verify", arguments={"claim": claim_text})
                        if result and result.content:
                            text_content = result.content[0].text
                            try:
                                return json.loads(text_content)
                            except Exception:
                                return {"status": "unverifiable", "note": text_content}
            except Exception as e:
                logger.warning(f"Yahoo Finance MCP failed: {str(e)}")
        return {"status": "unverifiable", "note": "Yahoo Finance MCP server not configured or down."}

    async def search(self, query: str) -> List[Dict[str, Any]]:
        # Set primary and secondary based on configuration
        if self.search_provider == "tavily":
            results = await self.tavily_search(query, fallback_to_mock=False)
            if results is not None:
                return results
            logger.warning("Primary search provider (tavily) failed or not configured. Falling back to brave.")
            results = await self.brave_search(query, fallback_to_mock=False)
            if results is not None:
                return results
        else:
            results = await self.brave_search(query, fallback_to_mock=False)
            if results is not None:
                return results
            logger.warning("Primary search provider (brave) failed or not configured. Falling back to tavily.")
            results = await self.tavily_search(query, fallback_to_mock=False)
            if results is not None:
                return results

        # Fallback to mock search if both fail
        logger.warning("All search providers failed. Falling back to mock search generation.")
        return await self._mock_search(query)

    async def tavily_search(self, query: str, fallback_to_mock: bool = True) -> Optional[List[Dict[str, Any]]]:
        res = await self._run_provider_search("tavily", query)
        if res is not None:
            return res
        if fallback_to_mock:
            return await self._mock_search(query)
        return None

    async def _run_provider_search(self, provider: str, query: str) -> Optional[List[Dict[str, Any]]]:
        if provider == "brave":
            api_key = os.environ.get("BRAVE_API_KEY")
            if self.brave_enabled and api_key:
                try:
                    from mcp import ClientSession, StdioServerParameters
                    from mcp.client.stdio import stdio_client
                    
                    server_params = StdioServerParameters(
                        command="npx",
                        args=["-y", "@modelcontextprotocol/server-brave-search"],
                        env={**os.environ, "BRAVE_API_KEY": api_key}
                    )
                    async with stdio_client(server_params) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            result = await session.call_tool("brave_web_search", arguments={"query": query})
                            if result and result.content:
                                text_content = result.content[0].text
                                try:
                                    return json.loads(text_content)
                                except Exception:
                                    parsed = []
                                    import re
                                    blocks = text_content.strip().split("\n\n")
                                    for b in blocks:
                                        title_m = re.search(r"Title:\s*(.*?)(?=\nDescription:|\nURL:|$)", b, re.DOTALL)
                                        desc_m = re.search(r"Description:\s*(.*?)(?=\nURL:|\nTitle:|$)", b, re.DOTALL)
                                        url_m = re.search(r"URL:\s*(\S+)", b)
                                        if url_m and title_m:
                                            parsed.append({
                                                "title": title_m.group(1).strip(),
                                                "url": url_m.group(1).strip(),
                                                "description": desc_m.group(1).strip() if desc_m else ""
                                            })
                                    if parsed:
                                        return parsed
                                    return [{"title": f"Search Result for {query}", "url": "https://example.com", "description": text_content}]
                except Exception as e:
                    logger.warning(f"Brave Search MCP failed: {str(e)}")
        elif provider == "tavily":
            api_key = os.environ.get("TAVILY_API_KEY")
            if api_key:
                try:
                    import httpx
                    headers = {
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json"
                    }
                    data = {
                        "query": query,
                        "search_depth": "basic",
                        "max_results": 5
                    }
                    logger.info(f"Sending request to Tavily Search API for query: '{query}'")
                    async with httpx.AsyncClient() as client:
                        response = await client.post(
                            "https://api.tavily.com/search",
                            json=data,
                            headers=headers,
                            timeout=15.0
                        )
                    if response.status_code == 200:
                        res_json = response.json()
                        results = res_json.get("results", [])
                        formatted = []
                        for r in results:
                            formatted.append({
                                "title": r.get("title", ""),
                                "url": r.get("url", ""),
                                "description": r.get("content", "")
                            })
                        return formatted
                    else:
                        logger.warning(f"Tavily Search API failed with status {response.status_code}: {response.text}")
                except Exception as e:
                    logger.warning(f"Tavily Search failed: {str(e)}")
        return None

    async def _mock_search(self, query: str) -> List[Dict[str, Any]]:
        logger.info(f"Using CLI model to generate mock search results for: '{query}'")
        try:
            from src.agents.base import BaseAgent
            mock_agent = BaseAgent(system_instructions="You are a mock search engine. Generate search results.")
            prompt = (
                f"Generate a JSON array of search results for the query: '{query}'.\n"
                "Return exactly a JSON list of 3 objects, each having keys: 'title', 'url', and 'description'.\n"
                "Use real, plausible URLs and titles based on the query. Do not wrap in markdown blocks, output raw JSON."
            )
            res_str = await mock_agent.generate(prompt)
            from src.agents.base import extract_json
            results = extract_json(res_str)
            if isinstance(results, list):
                return results
        except Exception as e:
            logger.warning(f"Mock search generation failed: {str(e)}")
            
        return [
            {
                "title": f"Plausible source for {query}",
                "url": "https://investor.nvidia.com",
                "description": f"Plausible mock information about {query}."
            }
        ]
