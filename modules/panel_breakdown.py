import json
import re
import logging
from models import Scene, Panel
from core.openrouter_client import OpenRouterClient
from core.prompts import load_prompt

logger = logging.getLogger(__name__)


def _estimate_panel_count(scene: Scene) -> int:
    """Estimate the number of panels needed for a scene.
    
    Based on word count (50 words per panel) and dialogue count.
    Returns a value between 3 and 8.
    """
    word_count = scene.word_count()
    dialogue_count = len(scene.extract_dialogue())
    
    # Base panels: 3-8 based on word count (50 words per panel)
    base_panels = max(3, min(8, word_count // 50))
    
    # Add extra panel if heavy on dialogue
    if dialogue_count > 3:
        base_panels = min(base_panels + 1, 8)
    
    logger.debug(f"Scene {scene.id}: word_count={word_count}, dialogue_count={dialogue_count}, estimated_panels={base_panels}")
    return base_panels


def breakdown_scene(scene: Scene, panel_count: int = None, client: OpenRouterClient = None) -> list[Panel]:
    """Break down a scene into panels using LLM.
    
    Args:
        scene: Scene object to break down
        panel_count: Optional panel count. If None, will be estimated dynamically.
        client: OpenRouterClient instance
    """
    # Estimate panel count if not provided
    if panel_count is None:
        panel_count = _estimate_panel_count(scene)
    
    logger.info(f"Breaking down scene {scene.id} into {panel_count} panels")
    
    # Format scene data for prompt
    scene_text = f"""Summary: {scene.summary}
Location: {scene.location}
Characters: {', '.join(scene.characters_present)}
Mood: {scene.mood}
Source text: {scene.source_text}"""
    logger.debug(f"Scene text length: {len(scene_text)} characters")
    
    try:
        # Load prompt and format
        prompt_text = load_prompt(
            "panel_breakdown",
            scene=scene_text,
            panel_count=panel_count,
            scene_id=scene.id
        )
        logger.debug("Panel breakdown prompt loaded")
    except Exception as e:
        error_msg = f"Failed to load panel breakdown prompt for scene {scene.id}: {e}"
        logger.error(error_msg)
        raise
    
    try:
        # Call LLM with system role
        system_message = {
            "role": "system",
            "content": "You are an expert manga storyboard artist and writer. Create detailed panel breakdowns that balance visual storytelling with narrative progression."
        }
        user_message = {"role": "user", "content": prompt_text}
        messages = [system_message, user_message]
        logger.debug(f"Calling LLM for panel breakdown of scene {scene.id}")
        response = client.chat_completion(messages, model="anthropic/claude-sonnet-4")
        logger.debug(f"LLM response received, length: {len(response)} characters")
    except Exception as e:
        error_msg = f"LLM call failed during panel breakdown for scene {scene.id}: {e}"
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
        panels_data = json.loads(json_text)
        logger.debug(f"Successfully parsed JSON, found {len(panels_data)} panels")
    except json.JSONDecodeError as e:
        logger.warning(f"Initial JSON parse failed: {e}, attempting to extract JSON array")
        # Try to extract JSON array from text
        array_match = re.search(r'\[.*\]', json_text, re.DOTALL)
        if array_match:
            try:
                panels_data = json.loads(array_match.group(0))
                logger.debug("Successfully extracted and parsed JSON array")
            except json.JSONDecodeError as e2:
                error_msg = f"Failed to parse JSON from LLM response for scene {scene.id}: {e2}"
                logger.error(error_msg)
                raise ValueError(error_msg)
        else:
            error_msg = f"Failed to find JSON array in response for scene {scene.id}"
            logger.error(error_msg)
            raise ValueError(error_msg)
    
    # Convert to Panel objects and normalize dialogue
    panels = []
    for i, panel_data in enumerate(panels_data):
        try:
            # Normalize dialogue to list[dict] format
            dialogue = panel_data.get("dialogue", [])
            if not isinstance(dialogue, list):
                logger.debug(f"Panel {i+1} dialogue is not a list, normalizing")
                dialogue = []
            
            # Normalize dialogue - support both new structured format and old simple format
            normalized_dialogue = []
            for item in dialogue:
                if isinstance(item, dict):
                    if "character" in item and "text" in item:
                        # New format with emotion and bubble_type
                        dialogue_item = {
                            "character": item["character"],
                            "text": item["text"],
                            "emotion": item.get("emotion", "neutral"),
                            "bubble_type": item.get("bubble_type", "speech")
                        }
                        normalized_dialogue.append(dialogue_item)
            
            # Handle sound effects
            sound_effects = panel_data.get("sound_effects", [])
            normalized_sound_effects = []
            if sound_effects:
                for item in sound_effects:
                    if isinstance(item, dict):
                        if "text" in item:
                            normalized_sound_effects.append(item)
                        else:
                            # Simple format: just text
                            normalized_sound_effects.append({"text": str(item)})
                    elif isinstance(item, str):
                        normalized_sound_effects.append({"text": item})
            
            panel = Panel(
                id=f"{scene.id}_p{i+1}",
                scene_id=scene.id,
                sequence=i+1,
                description=panel_data.get("description", panel_data.get("visual_description", "")),
                dialogue=normalized_dialogue,
                camera_angle=panel_data.get("camera_angle", "medium"),
                characters=panel_data.get("characters", []),
                action=panel_data.get("action", ""),
                sound_effects=normalized_sound_effects if normalized_sound_effects else None,
                image_path=None
            )
            panels.append(panel)
            logger.debug(f"Created panel {panel.id} with {len(normalized_dialogue)} dialogue items")
        except Exception as e:
            logger.warning(f"Error creating panel {i+1} from scene {scene.id}: {e}, skipping")
            continue
    
    logger.info(f"Scene {scene.id} breakdown complete: {len(panels)} panels created")
    return panels
