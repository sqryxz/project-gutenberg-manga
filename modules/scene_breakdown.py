import json
import re
import logging
from models import Chapter, Character, Scene
from core.openrouter_client import OpenRouterClient
from core.prompts import load_prompt

logger = logging.getLogger(__name__)


def breakdown_chapter(chapter: Chapter, characters: dict[str, Character], client: OpenRouterClient) -> list[Scene]:
    """Break down a chapter into scenes using LLM."""
    logger.info(f"Breaking down chapter {chapter.number} ({chapter.id}): {chapter.title}")
    
    # Prepare character names list
    character_names = list(characters.keys())
    characters_text = ", ".join(character_names) if character_names else "None"
    logger.debug(f"Chapter has {len(character_names)} known characters")
    
    try:
        # Load prompt and format
        prompt_text = load_prompt(
            "scene_breakdown",
            chapter_content=chapter.content,
            characters=characters_text,
            chapter_id=chapter.id
        )
        logger.debug(f"Scene breakdown prompt loaded, chapter content length: {len(chapter.content)} characters")
    except Exception as e:
        error_msg = f"Failed to load scene breakdown prompt for chapter {chapter.id}: {e}"
        logger.error(error_msg)
        raise
    
    try:
        # Call LLM
        messages = [{"role": "user", "content": prompt_text}]
        logger.debug(f"Calling LLM for scene breakdown of chapter {chapter.id}")
        response = client.chat_completion(messages, model="anthropic/claude-sonnet-4")
        logger.debug(f"LLM response received, length: {len(response)} characters")
    except Exception as e:
        error_msg = f"LLM call failed during scene breakdown for chapter {chapter.id}: {e}"
        logger.error(error_msg)
        raise
    
    # Parse JSON from response
    json_text = response.strip()
    
    # Remove markdown code blocks if present
    json_match = re.search(r'```(?:json)?\s*(\[.*?\])\s*```', json_text, re.DOTALL)
    if json_match:
        json_text = json_match.group(1)
        logger.debug("Removed markdown code blocks from response")
    
    # Try to parse JSON
    try:
        scenes_data = json.loads(json_text)
        logger.debug(f"Successfully parsed JSON, found {len(scenes_data)} scenes")
    except json.JSONDecodeError as e:
        logger.warning(f"Initial JSON parse failed: {e}, attempting to extract JSON array")
        # Try to extract JSON array from text
        array_match = re.search(r'\[.*\]', json_text, re.DOTALL)
        if array_match:
            try:
                scenes_data = json.loads(array_match.group(0))
                logger.debug("Successfully extracted and parsed JSON array")
            except json.JSONDecodeError as e2:
                error_msg = f"Failed to parse JSON from LLM response for chapter {chapter.id}: {e2}"
                logger.error(error_msg)
                raise ValueError(error_msg)
        else:
            error_msg = f"Failed to find JSON array in response for chapter {chapter.id}"
            logger.error(error_msg)
            raise ValueError(error_msg)
    
    # Convert to Scene objects and validate characters
    scenes = []
    for i, scene_data in enumerate(scenes_data):
        try:
            # Filter characters_present to only include names that exist
            characters_present = scene_data.get("characters_present", [])
            valid_characters = [name for name in characters_present if name in characters]
            
            # Log warnings for unknown names
            invalid_characters = [name for name in characters_present if name not in characters]
            if invalid_characters:
                logger.warning(f"Unknown characters in scene {i+1} of chapter {chapter.id}: {invalid_characters}")
            
            scene = Scene(
                id=f"{chapter.id}_s{i+1}",
                chapter_id=chapter.id,
                sequence=i+1,
                summary=scene_data.get("summary", ""),
                location=scene_data.get("location", ""),
                characters_present=valid_characters,
                mood=scene_data.get("mood", ""),
                source_text=scene_data.get("source_text", "")
            )
            scenes.append(scene)
            logger.debug(f"Created scene {scene.id}: {scene.summary[:50]}...")
        except Exception as e:
            logger.warning(f"Error creating scene {i+1} from chapter {chapter.id}: {e}, skipping")
            continue
    
    logger.info(f"Chapter {chapter.id} breakdown complete: {len(scenes)} scenes created")
    return scenes
