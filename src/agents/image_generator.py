import os
import json
import logging
from typing import List, Dict, Any, Optional
from src.agents.base import BaseAgent, QuotaExceededError
from src.run_logger import RunLogger

logger = logging.getLogger("research-plus")

class ImageGeneratorAgent(BaseAgent):
    """
    Agent responsible for crafting context-aware visual image prompts,
    generating candidate header images for blog posts, saving them to the output folder,
    and attaching the selected image to blogpost.md ONLY after explicit user approval.
    """
    def __init__(self, prompt_template_path: str = "config/prompts/writer_image_prompts.md"):
        template = ""
        if os.path.exists(prompt_template_path):
            with open(prompt_template_path, "r", encoding="utf-8") as f:
                template = f.read()
        else:
            template = (
                "You are an expert visual director. Based on the blog post content and thesis provided, "
                "generate 3 distinct visual concepts for high-quality landscape header images (16:9 aspect ratio).\n"
                "Return a JSON array of objects with keys: 'option_id', 'title', 'style', 'concept_description', 'generation_prompt'."
            )
        super().__init__(system_instructions=template)

    async def create_image_prompts(self, topic: str, blog_content: str) -> List[Dict[str, Any]]:
        prompt = (
            f"Topic: {topic}\n\n"
            f"Blog Post Content Snippet:\n{blog_content[:2000]}\n\n"
            "Generate 3 distinct visual concepts for header images suitable for a tech blog post. "
            "Respond strictly in JSON format as a list of 3 objects."
        )
        try:
            raw_response = await self.generate(prompt)
            from src.agents.base import extract_json
            concepts = extract_json(raw_response)
            if isinstance(concepts, list) and len(concepts) >= 3:
                return concepts[:3]
        except Exception as e:
            logger.warning(f"Failed to extract JSON image prompts from agent, using default fallback concepts: {e}")
        
        # Fallback concepts
        return [
            {
                "option_id": 1,
                "title": "Modern Abstract Tech (Sleek Dark Mode & Glassmorphism)",
                "style": "Modern Abstract",
                "concept_description": "Abstract 3D visual of custom modular code blocks and glowing glassmorphic structures vs pre-fabricated components.",
                "generation_prompt": "Sleek 3D render of glowing glassmorphic software architecture blocks and neon code nodes in dark mode, 16:9 aspect ratio, hyper-detailed, clean tech editorial style"
            },
            {
                "option_id": 2,
                "title": "Isometric Technical Architecture",
                "style": "Isometric Blueprint",
                "concept_description": "Isometric technical illustration of a complex software factory engine assembled block-by-block next to standardized cloud API modules.",
                "generation_prompt": "Isometric 3D blueprint illustration of high-speed developer code assembly line and software modules, dark slate background, vibrant cyan and amber accents, 16:9 aspect ratio"
            },
            {
                "option_id": 3,
                "title": "Minimalist Editorial Vector Art",
                "style": "Minimalist Vector",
                "concept_description": "Minimalist flat vector art symbolizing the build vs buy decision scale and developer velocity trap.",
                "generation_prompt": "Minimalist vector illustration showing developer velocity vs feature value balance scale, clean gradient background, high-end editorial tech magazine style, 16:9 aspect ratio"
            }
        ]

    def record_options_manifest(self, output_dir: str, concepts: List[Dict[str, Any]], image_paths: List[str]) -> str:
        manifest_path = os.path.join(output_dir, "image_options.json")
        manifest = {
            "status": "pending_user_review",
            "instructions": "Review the generated image options in this folder. Once selected, approve one image to attach to blogpost.md.",
            "options": []
        }
        for concept, img_path in zip(concepts, image_paths):
            manifest["options"].append({
                "option_id": concept.get("option_id"),
                "title": concept.get("title"),
                "style": concept.get("style"),
                "description": concept.get("concept_description"),
                "prompt": concept.get("generation_prompt"),
                "filename": os.path.basename(img_path),
                "filepath": img_path
            })
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
        return manifest_path

    @staticmethod
    def attach_approved_image(output_dir: str, image_filename: str) -> str:
        """
        Attaches the user-approved image to blogpost.md.
        Inserts the markdown image header right after front-matter (if present) or at the top of the file.
        """
        blogpost_path = os.path.join(output_dir, "blogpost.md")
        if not os.path.exists(blogpost_path):
            raise FileNotFoundError(f"blogpost.md not found in {output_dir}")

        image_file_path = os.path.join(output_dir, image_filename)
        if not os.path.exists(image_file_path):
            raise FileNotFoundError(f"Approved image file '{image_filename}' does not exist in {output_dir}")

        with open(blogpost_path, "r", encoding="utf-8") as f:
            content = f.read()

        image_markdown = f"\n![Header Image](./{image_filename})\n"

        # Check if file has YAML front-matter
        if content.startswith("---"):
            second_dash = content.find("---", 3)
            if second_dash != -1:
                end_of_frontmatter = second_dash + 3
                new_content = content[:end_of_frontmatter] + "\n" + image_markdown + content[end_of_frontmatter:]
            else:
                new_content = image_markdown + content
        else:
            new_content = image_markdown + content

        with open(blogpost_path, "w", encoding="utf-8") as f:
            f.write(new_content)

        # Update manifest if present
        manifest_path = os.path.join(output_dir, "image_options.json")
        if os.path.exists(manifest_path):
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest = json.load(f)
            manifest["status"] = "approved"
            manifest["approved_image"] = image_filename
            with open(manifest_path, "w", encoding="utf-8") as f:
                json.dump(manifest, f, indent=2)

        return blogpost_path
