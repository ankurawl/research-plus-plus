import argparse
import asyncio
import sys
from dotenv import load_dotenv

# Load environment variables from .env file if it exists
load_dotenv()

from src.pipeline import PipelineRunner

def main():
    parser = argparse.ArgumentParser(description="Research Plus: Sequential Multi-Agent Research Pipeline")
    parser.add_argument("--topic", type=str, help="Research topic or query string")
    parser.add_argument("--rewrite-marketing", type=str, help="Path to an existing run output directory to regenerate blog and LinkedIn posts")
    parser.add_argument("--budget", type=int, default=None, help="Global token budget ceiling limit")
    parser.add_argument("--no-cache", action="store_true", help="Bypass local cache reads")

    args = parser.parse_args()
    
    if not args.topic and not args.rewrite_marketing:
        parser.error("Either --topic or --rewrite-marketing must be specified.")
    
    if args.rewrite_marketing:
        runner = PipelineRunner(
            budget_limit=args.budget,
            use_cache=not args.no_cache
        )
        asyncio.run(runner.rewrite_marketing_posts(args.rewrite_marketing))
    else:
        runner = PipelineRunner(
            topic=args.topic,
            budget_limit=args.budget,
            use_cache=not args.no_cache
        )
        asyncio.run(runner.run())

if __name__ == "__main__":
    main()
