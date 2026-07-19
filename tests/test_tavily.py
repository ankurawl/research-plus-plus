import unittest
from unittest.mock import patch, AsyncMock, MagicMock
from src.mcp_client import McpClientManager

class TestSearchRouting(unittest.TestCase):
    def test_routing_brave(self):
        # Settings with brave as provider
        settings = {
            "search": {
                "provider": "brave"
            },
            "mcp_servers": {
                "brave_search": {
                    "enabled": True
                }
            }
        }
        manager = McpClientManager(settings)
        self.assertEqual(manager.search_provider, "brave")
        
        # Test search routing to brave_search
        with patch.object(manager, 'brave_search', new_callable=AsyncMock) as mock_brave:
            mock_brave.return_value = [{"title": "Brave result", "url": "https://brave.com", "description": "Brave search"}]
            import asyncio
            results = asyncio.run(manager.search("test query"))
            mock_brave.assert_called_once_with("test query", fallback_to_mock=False)
            self.assertEqual(results[0]["title"], "Brave result")

    def test_routing_tavily(self):
        # Settings with tavily as provider
        settings = {
            "search": {
                "provider": "tavily"
            }
        }
        manager = McpClientManager(settings)
        self.assertEqual(manager.search_provider, "tavily")
        
        # Test search routing to tavily_search
        with patch.object(manager, 'tavily_search', new_callable=AsyncMock) as mock_tavily:
            mock_tavily.return_value = [{"title": "Tavily result", "url": "https://tavily.com", "description": "Tavily search"}]
            import asyncio
            results = asyncio.run(manager.search("test query"))
            mock_tavily.assert_called_once_with("test query", fallback_to_mock=False)
            self.assertEqual(results[0]["title"], "Tavily result")

    @patch("httpx.AsyncClient.post")
    @patch.dict("os.environ", {"TAVILY_API_KEY": "test-key"})
    def test_tavily_search_success(self, mock_post):
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.json = MagicMock(return_value={
            "results": [
                {
                    "title": "Tavily Result 1",
                    "url": "https://tavily.com/1",
                    "content": "Description of Tavily 1"
                }
            ]
        })
        mock_post.return_value = mock_response

        settings = {"search": {"provider": "tavily"}}
        manager = McpClientManager(settings)

        import asyncio
        results = asyncio.run(manager.tavily_search("test query"))

        # Verify post arguments
        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        self.assertEqual(args[0], "https://api.tavily.com/search")
        self.assertEqual(kwargs["json"]["query"], "test query")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-key")

        # Verify output parsing
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Tavily Result 1")
        self.assertEqual(results[0]["url"], "https://tavily.com/1")
        self.assertEqual(results[0]["description"], "Description of Tavily 1")

    @patch("httpx.AsyncClient.post")
    @patch.dict("os.environ", {"TAVILY_API_KEY": "test-key"})
    def test_tavily_search_failure_fallback(self, mock_post):
        # API returns error
        mock_response = AsyncMock()
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"
        mock_post.return_value = mock_response

        settings = {"search": {"provider": "tavily"}}
        manager = McpClientManager(settings)

        # Mock the entire BaseAgent to avoid actual connection setup & validation
        with patch("src.agents.base.BaseAgent") as MockBaseAgent:
            mock_instance = AsyncMock()
            mock_instance.generate.return_value = '[\n  {"title": "Fallback Result", "url": "https://fallback.com", "description": "Fallback text"}\n]'
            MockBaseAgent.return_value = mock_instance

            import asyncio
            results = asyncio.run(manager.tavily_search("test query"))
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["title"], "Fallback Result")

    def test_fallback_from_brave_to_tavily(self):
        # Settings with brave as provider
        settings = {
            "search": {
                "provider": "brave"
            }
        }
        manager = McpClientManager(settings)

        # Mock _run_provider_search to return None for brave, but list for tavily
        async def mock_run_provider_search(provider, query):
            if provider == "brave":
                return None
            elif provider == "tavily":
                return [{"title": "Tavily Fallback Result", "url": "https://tavily.com", "description": "Tavily description"}]
            return None

        with patch.object(manager, '_run_provider_search', side_effect=mock_run_provider_search) as mock_run:
            import asyncio
            results = asyncio.run(manager.search("test query"))
            
            # Check that it tried brave first, then fell back to tavily
            mock_run.assert_any_call("brave", "test query")
            mock_run.assert_any_call("tavily", "test query")
            self.assertEqual(results[0]["title"], "Tavily Fallback Result")

if __name__ == "__main__":
    unittest.main()
