from pydantic import BaseModel
from typing import Optional


class DialogueLine(BaseModel):
    """Structured dialogue line with emotion and bubble type."""
    character: str
    text: str
    emotion: str  # neutral | happy | sad | angry | shocked | worried | excited | scared
    bubble_type: str  # speech | thought | shout | whisper | narration


class SoundEffect(BaseModel):
    """Sound effect with optional intensity."""
    text: str
    intensity: Optional[str] = None  # e.g., "loud", "soft", "muffled"


class Panel(BaseModel):
    id: str
    scene_id: str
    sequence: int
    description: str  # Also serves as visual_description (30-60 words)
    dialogue: list[dict]  # Can contain DialogueLine dicts or simple dicts for backward compatibility
    camera_angle: str  # close-up | medium | wide | extreme-wide | bird-eye | worm-eye
    characters: list[str]
    action: str
    sound_effects: Optional[list[dict]] = None  # Can contain SoundEffect dicts or simple strings
    image_path: Optional[str] = None
    panel_number: Optional[int] = None  # Global sequential number across all scenes
    
    def get_dialogue_lines(self) -> list[DialogueLine]:
        """Convert dialogue dicts to DialogueLine objects."""
        lines = []
        for item in self.dialogue:
            if isinstance(item, dict):
                # Handle both new structured format and old simple format
                if "emotion" in item and "bubble_type" in item:
                    lines.append(DialogueLine(**item))
                elif "character" in item and "text" in item:
                    # Old format - create with defaults
                    lines.append(DialogueLine(
                        character=item["character"],
                        text=item["text"],
                        emotion=item.get("emotion", "neutral"),
                        bubble_type=item.get("bubble_type", "speech")
                    ))
        return lines
    
    def get_sound_effects(self) -> list[SoundEffect]:
        """Convert sound_effects to SoundEffect objects."""
        if not self.sound_effects:
            return []
        effects = []
        for item in self.sound_effects:
            if isinstance(item, dict):
                if "text" in item:
                    effects.append(SoundEffect(**item))
                else:
                    # Simple string format
                    effects.append(SoundEffect(text=str(item)))
            elif isinstance(item, str):
                effects.append(SoundEffect(text=item))
        return effects
