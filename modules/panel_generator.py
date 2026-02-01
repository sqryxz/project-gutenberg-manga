import logging
from pathlib import Path
from models import Panel, Character
from core.openrouter_client import OpenRouterClient
from core.prompts import load_prompt

logger = logging.getLogger(__name__)


def normalize_character_name(partial_name: str, character_refs: dict[str, Character]) -> str:
    """Normalize a character name to its full name as defined in character generation.
    
    Args:
        partial_name: The character name from panel (might be partial like "Dorian")
        character_refs: Dictionary of Character objects keyed by their full names
    
    Returns:
        The full character name if found, otherwise returns the original partial_name
    """
    # First try exact match (case-sensitive)
    if partial_name in character_refs:
        return character_refs[partial_name].name
    
    # Try case-insensitive match
    for full_name, char in character_refs.items():
        if full_name.lower() == partial_name.lower():
            return char.name
    
    # Try substring matching: check if partial_name is contained in full_name
    # or if full_name is contained in partial_name (handles both directions)
    for full_name, char in character_refs.items():
        full_lower = full_name.lower()
        partial_lower = partial_name.lower()
        
        # Check if partial name matches the start of full name (e.g., "Dorian" -> "Dorian Gray")
        if full_lower.startswith(partial_lower + " ") or full_lower == partial_lower:
            return char.name
        
        # Check if partial name matches any word in full name
        full_words = full_lower.split()
        if partial_lower in full_words:
            return char.name
    
    # If no match found, log warning and return original
    logger.warning(f"Could not normalize character name '{partial_name}' to full name. Using as-is.")
    return partial_name


def build_image_prompt(panel: Panel, character_refs: dict[str, Character], style: str) -> str:
    """Build detailed image generation prompt for a panel.
    
    Ensures that all character names use the full name as defined in character generation.
    """
    # Get character visual descriptions for present characters
    character_descriptions = []
    for char_name in panel.characters:
        # Normalize the character name to its full name
        full_name = normalize_character_name(char_name, character_refs)
        
        # Find the character object - try by key first, then by Character.name property
        char = None
        if full_name in character_refs:
            char = character_refs[full_name]
        else:
            # Fallback: search by Character.name property (handles case where key != name)
            for ref_char in character_refs.values():
                if ref_char.name == full_name or ref_char.name.lower() == full_name.lower():
                    char = ref_char
                    break
        
        if char:
            # Use the full name from the Character object, not the panel's char_name
            # This ensures consistency with character generation step
            char_desc = f"{char.name}: {char.visual_description}"
            character_descriptions.append(char_desc)
        else:
            logger.warning(f"Character '{char_name}' (normalized to '{full_name}') not found in character_refs for panel {panel.id}")
    
    characters_text = "\n".join(character_descriptions) if character_descriptions else "No specific characters"
    
    # Load and format prompt
    prompt = load_prompt(
        "panel_image",
        panel_description=panel.description,
        characters=characters_text,
        style=style
    )
    
    return prompt


def generate_panel_image(
    panel: Panel,
    character_refs: dict[str, Character],
    style: str,
    client: OpenRouterClient,
    output_base_dir: str = "output"
) -> str:
    """Generate panel image and save to file.
    
    Args:
        panel: Panel object
        character_refs: Dictionary of Character objects
        style: Art style string
        client: OpenRouterClient instance
        output_base_dir: Base output directory (default: "output"). If project-specific, should be like "output/dorian-gray"
    """
    logger.info(f"Generating image for panel {panel.id}")
    
    try:
        # Build prompt
        prompt = build_image_prompt(panel, character_refs, style)
        logger.debug(f"Panel prompt built, length: {len(prompt)} characters, characters: {panel.characters}")
    except Exception as e:
        error_msg = f"Failed to build image prompt for panel {panel.id}: {e}"
        logger.error(error_msg)
        raise
    
    try:
        # Generate image
        from config.settings import MODELS
        import time
        start_time = time.time()
        logger.info(f"  API request for {panel.id} (prompt length: {len(prompt)} chars)")
        image_bytes = client.generate_image(prompt, model=MODELS["image"], size="1024x1024")
        elapsed = time.time() - start_time
        logger.info(f"  ✓ API response received for {panel.id} ({elapsed:.1f}s, {len(image_bytes)} bytes)")
    except Exception as e:
        error_msg = f"Failed to generate image for panel {panel.id}: {e}"
        logger.error(f"  ✗ {error_msg}")
        raise
    
    try:
        # Save to file
        output_dir = Path(output_base_dir) / "panels"
        output_dir.mkdir(parents=True, exist_ok=True)
        logger.debug(f"Output directory ensured: {output_dir}")
        
        image_path = output_dir / f"{panel.id}.png"
        image_path.write_bytes(image_bytes)
        logger.info(f"Panel image saved: {image_path}")
        
        # Update panel with image path
        panel.image_path = str(image_path)
        
        return str(image_path)
    except Exception as e:
        error_msg = f"Failed to save panel image for {panel.id} to {image_path}: {e}"
        logger.error(error_msg)
        raise
