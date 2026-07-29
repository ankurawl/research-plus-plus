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
    parser.add_argument("--generate-images", type=str, help="Path to an output directory to generate blog header image draft concepts")
    parser.add_argument("--approve-image", type=str, help="Filename of approved image to attach to blogpost.md (requires --output-dir)")
    parser.add_argument("--output-dir", type=str, help="Path to research output directory for image approval")
    parser.add_argument("--budget", type=int, default=None, help="Global token budget ceiling limit")
    parser.add_argument("--no-cache", action="store_true", help="Bypass local cache reads")

    args = parser.parse_args()
    
    if args.approve_image:
        if not args.output_dir:
            parser.error("--approve-image requires --output-dir to be specified.")
        updated_path = PipelineRunner.approve_blog_image(args.output_dir, args.approve_image)
        print(f"Successfully attached approved image '{args.approve_image}' to {updated_path}")
        return

    if args.generate_images:
        runner = PipelineRunner(budget_limit=args.budget, use_cache=not args.no_cache)
        concepts = asyncio.run(runner.generate_image_options(args.generate_images))
        print(f"Generated {len(concepts)} image options for {args.generate_images}:")
        import json
        print(json.dumps(concepts, indent=2))
        return

    if not args.topic and not args.rewrite_marketing:
        parser.error("Either --topic, --rewrite-marketing, --generate-images, or --approve-image must be specified.")

    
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
