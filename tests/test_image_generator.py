import os
import json
import pytest
from src.agents.image_generator import ImageGeneratorAgent

def test_record_options_manifest(tmp_path):
    output_dir = str(tmp_path)
    agent = ImageGeneratorAgent()
    concepts = [
        {
            "option_id": 1,
            "title": "Concept 1",
            "style": "Style 1",
            "concept_description": "Desc 1",
            "generation_prompt": "Prompt 1"
        }
    ]
    img_paths = [os.path.join(output_dir, "header_option_1.png")]
    
    # Write dummy image file
    with open(img_paths[0], "w") as f:
        f.write("dummy")
        
    manifest_path = agent.record_options_manifest(output_dir, concepts, img_paths)
    assert os.path.exists(manifest_path)
    
    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert data["status"] == "pending_user_review"
    assert len(data["options"]) == 1
    assert data["options"][0]["filename"] == "header_option_1.png"

def test_attach_approved_image(tmp_path):
    output_dir = str(tmp_path)
    blogpost_path = os.path.join(output_dir, "blogpost.md")
    
    content = "---\ntitle: Sample Post\n---\n\n# Main Title\n\nSome body content."
    with open(blogpost_path, "w", encoding="utf-8") as f:
        f.write(content)
        
    image_filename = "header_option_1.png"
    image_file_path = os.path.join(output_dir, image_filename)
    with open(image_file_path, "w") as f:
        f.write("dummy image data")
        
    updated_path = ImageGeneratorAgent.attach_approved_image(output_dir, image_filename)
    assert updated_path == blogpost_path
    
    with open(blogpost_path, "r", encoding="utf-8") as f:
        new_content = f.read()
        
    assert "![Header Image](./header_option_1.png)" in new_content
    assert new_content.startswith("---\ntitle: Sample Post\n---")
