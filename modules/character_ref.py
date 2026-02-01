import json
import re
import logging
from pathlib import Path
from models import Book, Character
from core.openrouter_client import OpenRouterClient
from core.prompts import load_prompt

logger = logging.getLogger(__name__)


def extract_characters(book: Book, client: OpenRouterClient) -> list[Character]:
    """Extract characters from book using LLM."""
    logger.info("Starting character extraction from first 3 chapters")
    
    if not book.chapters:
        logger.warning("No chapters found in book")
        return []
    
    # Concatenate first 3 chapters
    text_parts = []
    chapters_to_process = book.chapters[:3]
    logger.debug(f"Processing {len(chapters_to_process)} chapters for character extraction")
    
    for chapter in chapters_to_process:
        text_parts.append(f"Chapter {chapter.number}: {chapter.title}\n{chapter.content}")
    
    text = "\n\n".join(text_parts)
    logger.debug(f"Total text length for character extraction: {len(text)} characters")
    
    try:
        # Load prompt and format
        prompt_text = load_prompt("character_extraction", text=text)
        logger.debug("Character extraction prompt loaded")
    except Exception as e:
        error_msg = f"Failed to load character extraction prompt: {e}"
        logger.error(error_msg)
        raise
    
    try:
        # Call LLM
        messages = [{"role": "user", "content": prompt_text}]
        logger.debug("Calling LLM for character extraction")
        response = client.chat_completion(messages, model="anthropic/claude-sonnet-4")
        logger.debug(f"LLM response received, length: {len(response)} characters")
    except Exception as e:
        error_msg = f"LLM call failed during character extraction: {e}"
        logger.error(error_msg)
        raise
    
    # Parse JSON from response (handle markdown code blocks)
    json_text = response.strip()
    
    # Remove markdown code blocks if present
    json_match = re.search(r'```(?:json)?\s*(\[.*?\])\s*```', json_text, re.DOTALL)
    if json_match:
        json_text = json_match.group(1)
        logger.debug("Removed markdown code blocks from response")
    
    # Try to parse JSON
    try:
        characters_data = json.loads(json_text)
        logger.debug(f"Successfully parsed JSON, found {len(characters_data)} characters")
    except json.JSONDecodeError as e:
        logger.warning(f"Initial JSON parse failed: {e}, attempting to extract JSON array")
        # Try to extract JSON array from text
        array_match = re.search(r'\[.*\]', json_text, re.DOTALL)
        if array_match:
            try:
                characters_data = json.loads(array_match.group(0))
                logger.debug("Successfully extracted and parsed JSON array")
            except json.JSONDecodeError as e2:
                error_msg = f"Failed to parse JSON from LLM response: {e2}. Response preview: {json_text[:200]}"
                logger.error(error_msg)
                raise ValueError(error_msg)
        else:
            error_msg = f"Failed to find JSON array in response. Response preview: {json_text[:200]}"
            logger.error(error_msg)
            raise ValueError(error_msg)
    
    # Convert to Character objects
    characters = []
    for i, char_data in enumerate(characters_data):
        try:
            if "name" not in char_data:
                logger.warning(f"Character data at index {i} missing 'name' field, skipping")
                continue
            
            character = Character(
                name=char_data["name"],
                description=char_data.get("description", ""),
                visual_description=char_data.get("visual_description", ""),
                first_appearance_chapter=1  # Default, could be improved
            )
            characters.append(character)
            logger.debug(f"Created character: {character.name}")
        except Exception as e:
            logger.warning(f"Error creating character from data at index {i}: {e}, skipping")
            continue
    
    logger.info(f"Character extraction complete: {len(characters)} characters extracted")
    return characters


def build_character_prompt(character: Character, style: str) -> str:
    """Build detailed image prompt for character reference sheet."""
    prompt = f"""Full body character reference sheet, neutral pose, front view.
Character: {character.name}
Visual description: {character.visual_description}
Art style: {style}
Reference sheet format with character standing in neutral pose, showing full body proportions, clothing details, and distinctive features."""
    return prompt


def generate_character_sheet(character: Character, style: str, client: OpenRouterClient, output_base_dir: str = "output") -> str:
    """Generate character reference image and save to file.
    
    Args:
        character: Character object
        style: Art style string
        client: OpenRouterClient instance
        output_base_dir: Base output directory (default: "output"). If project-specific, should be like "output/dorian-gray"
    """
    logger.info(f"Generating character sheet for: {character.name}")
    
    try:
        # Build prompt
        prompt = build_character_prompt(character, style)
        logger.debug(f"Character prompt built, length: {len(prompt)} characters")
    except Exception as e:
        error_msg = f"Failed to build character prompt for {character.name}: {e}"
        logger.error(error_msg)
        raise
    
    try:
        # Generate image
        from config.settings import MODELS
        logger.debug(f"Calling image generation API for {character.name}")
        image_bytes = client.generate_image(prompt, model=MODELS["image"], size="1024x1024")
        logger.debug(f"Image generated successfully, size: {len(image_bytes)} bytes")
    except Exception as e:
        error_msg = f"Failed to generate image for {character.name}: {e}"
        logger.error(error_msg)
        raise
    
    try:
        # Save to file
        output_dir = Path(output_base_dir) / "characters"
        output_dir.mkdir(parents=True, exist_ok=True)
        logger.debug(f"Output directory ensured: {output_dir}")
        
        # Sanitize filename
        safe_name = "".join(c if c.isalnum() or c in (' ', '-', '_') else '_' for c in character.name)
        safe_name = safe_name.replace(' ', '_')
        
        image_path = output_dir / f"{safe_name}.png"
        image_path.write_bytes(image_bytes)
        logger.info(f"Character sheet saved: {image_path}")
        
        return str(image_path)
    except Exception as e:
        error_msg = f"Failed to save character sheet for {character.name} to {image_path}: {e}"
        logger.error(error_msg)
        raise
