# Workflow Comparison: Described vs. Actual Implementation

This document compares the described workflow with the actual codebase implementation.

## Summary of Differences

The current implementation differs significantly from the described workflow in several key areas:

1. **Scene Parsing**: Uses LLM-based breakdown instead of text marker parsing
2. **Panel Count Estimation**: Uses fixed config value instead of dynamic estimation
3. **Panel Structure**: Simpler structure without emotion/bubble_type/sound_effects
4. **Character Tracking**: No appears_in_panels tracking
5. **Panel Numbering**: Per-scene sequence instead of global sequential numbering

---

## 1. Scene Parsing

### Described (text/parser.py)
- **Method**: Text marker-based parsing
- **Markers**: `---SCENE---` (case-insensitive, configurable)
- **Fallback**: Auto-split every N paragraphs if no markers
- **Scene Object Methods**:
  - `word_count()` - returns word count
  - `extract_dialogue()` - extracts dialogue lines
  - `start_line` / `end_line` - line number tracking

### Actual Implementation (modules/scene_breakdown.py)
- **Method**: LLM-based breakdown using `breakdown_chapter()`
- **Process**: Sends entire chapter to LLM with character list
- **Scene Object** (models/scene.py):
  - No `word_count()` method
  - No `extract_dialogue()` method
  - No `start_line` / `end_line` properties
  - Fields: `id`, `chapter_id`, `sequence`, `summary`, `location`, `characters_present`, `mood`, `source_text`

**Status**: ❌ **MISMATCH** - Completely different approach

---

## 2. Panel Count Estimation

### Described (llm/panel_writer.py)
```python
def _estimate_panel_count(self, scene: Scene) -> int:
    word_count = scene.word_count()
    dialogue_count = len(scene.extract_dialogue())
    
    # Base panels: 3-8 based on word count (50 words per panel)
    base_panels = max(3, min(8, word_count // 50))
    
    # Add extra panel if heavy on dialogue
    if dialogue_count > 3:
        base_panels = min(base_panels + 1, 8)
    
    return base_panels
```
- **Range**: 3-8 panels per scene
- **Logic**: Dynamic based on word count (50 words/panel) + dialogue count

### Actual Implementation (pipeline.py:148-150)
```python
def run_panel_breakdown(self) -> None:
    panel_count = self.config.get("panels_per_scene", DEFAULTS["panels_per_scene"])
    # ... uses fixed panel_count for all scenes
```
- **Default**: 4 panels per scene (from config/settings.py)
- **Logic**: Fixed value, same for all scenes
- **Config**: `DEFAULTS["panels_per_scene"] = 4`

**Status**: ❌ **MISMATCH** - No dynamic estimation, uses fixed config value

---

## 3. LLM Prompting Structure

### Described (llm/prompts.py)
**System Prompt Role**: Expert manga storyboard artist and writer

**Output JSON Structure**:
```json
{
  "panels": [{
    "panel_number": 1,
    "visual_description": "30-60 words describing composition...",
    "camera_angle": "close-up | medium | wide | extreme-wide | bird-eye | worm-eye",
    "characters": ["Character Names"],
    "dialogue": [{
      "character": "Name",
      "text": "Dialogue",
      "emotion": "neutral | happy | sad | angry | shocked | worried | excited | scared",
      "bubble_type": "speech | thought | shout | whisper | narration"
    }],
    "sound_effects": ["text or {text, intensity}"]
  }]
}
```

**Storytelling Rules**:
- First panel establishes scene (wider shot)
- Use close-ups for emotional moments
- Vary camera angles for visual interest
- Not every panel needs dialogue
- Include sound effects for actions (SLAM, CRASH)
- Show emotions visually rather than relying on text

### Actual Implementation (prompts/panel_breakdown.txt)
**Prompt**: Simple instruction to break scene into N panels

**Output JSON Structure**:
```json
[{
  "id": "placeholder",
  "scene_id": "{scene_id}",
  "sequence": 1,
  "description": "Visual description of the panel",
  "dialogue": [
    {"character": "Character Name", "text": "Dialogue text"}
  ],
  "camera_angle": "close-up",
  "characters": ["Character1"],
  "action": "Action description"
}]
```

**Differences**:
- ❌ No `emotion` field in dialogue
- ❌ No `bubble_type` field in dialogue
- ❌ No `sound_effects` field
- ❌ No `visual_description` (uses `description` instead)
- ❌ No storytelling rules in prompt
- ❌ No system role specification
- ✅ Has `camera_angle` (but simpler enum)
- ✅ Has `characters` list
- ✅ Has `dialogue` array (but simpler structure)

**Status**: ❌ **MISMATCH** - Missing emotion, bubble_type, sound_effects, and storytelling guidance

---

## 4. Panel Object Creation

### Described (models/panel.py)
```python
class Panel:
    panel_number: int  # Sequential across ALL scenes
    visual_description: str  # 30-60 words
    camera_angle: str  # Enum with specific values
    characters: list[str]
    dialogue: list[DialogueLine]  # Structured objects
    sound_effects: list[SoundEffect]  # Structured objects
    image_path: Optional[str]
```

**DialogueLine**:
```python
class DialogueLine:
    character: str
    text: str
    emotion: str  # Enum
    bubble_type: str  # Enum
```

**SoundEffect**:
```python
class SoundEffect:
    text: str
    intensity: Optional[str]
```

### Actual Implementation (models/panel.py)
```python
class Panel(BaseModel):
    id: str
    scene_id: str
    sequence: int  # Per-scene sequence (NOT global)
    description: str  # Not "visual_description"
    dialogue: list[dict]  # Simple dicts, not DialogueLine objects
    camera_angle: str  # Free-form string
    characters: list[str]
    action: str  # Additional field
    image_path: Optional[str] = None
```

**Dialogue Structure**:
```python
# Just dicts with character and text
{"character": "Name", "text": "Dialogue"}
```

**Differences**:
- ❌ `sequence` is per-scene, not global sequential numbering
- ❌ `description` instead of `visual_description`
- ❌ `dialogue` is `list[dict]` not `list[DialogueLine]`
- ❌ No `emotion` or `bubble_type` in dialogue
- ❌ No `sound_effects` field
- ✅ Has `action` field (not in described version)

**Status**: ❌ **MISMATCH** - Different structure, missing fields

---

## 5. Character Appearance Tracking

### Described
After generating all panels, the system updates which panels each character appears in:
- Creates `appears_in_panels` list for each character
- Used for consistency reference

### Actual Implementation (models/character.py)
```python
class Character(BaseModel):
    name: str
    description: str
    visual_description: str
    first_appearance_chapter: int
```

**Status**: ❌ **MISMATCH** - No `appears_in_panels` tracking exists

**Note**: Panel objects do have a `characters` list, so this could be computed, but it's not stored on Character objects.

---

## 6. Panel Numbering

### Described
- **Panel number**: Sequential across ALL scenes (global numbering)
- Example: Scene 1 has panels 1-5, Scene 2 has panels 6-10, etc.

### Actual Implementation
- **Panel sequence**: Per-scene sequence (1, 2, 3... within each scene)
- **Panel ID**: `{scene_id}_p{sequence}` (e.g., "ch1_s1_p1", "ch1_s2_p1")
- Example: Scene 1 has panels 1-4, Scene 2 also has panels 1-4, etc.

**Status**: ❌ **MISMATCH** - Uses per-scene sequence, not global numbering

---

## Summary Table

| Feature | Described | Actual | Status |
|---------|-----------|--------|--------|
| Scene Parsing | Text markers (`---SCENE---`) | LLM-based breakdown | ❌ Different |
| Scene Methods | `word_count()`, `extract_dialogue()` | None | ❌ Missing |
| Panel Count | Dynamic (3-8 based on word/dialogue) | Fixed config (default 4) | ❌ Different |
| Panel Numbering | Global sequential | Per-scene sequence | ❌ Different |
| Dialogue Structure | `DialogueLine` with emotion/bubble_type | Simple dict (character/text) | ❌ Missing fields |
| Sound Effects | `SoundEffect` objects | Not present | ❌ Missing |
| Character Tracking | `appears_in_panels` list | Not tracked | ❌ Missing |
| Prompt Structure | Detailed with storytelling rules | Simple instruction | ❌ Missing guidance |

---

## Recommendations

To align the implementation with the described workflow:

1. **Add Scene Methods**: Implement `word_count()` and `extract_dialogue()` on Scene model
2. **Implement Panel Estimation**: Create `_estimate_panel_count()` function in panel_breakdown.py
3. **Enhance Panel Model**: Add `sound_effects` field and structured dialogue with emotion/bubble_type
4. **Update Prompt**: Add storytelling rules and system role to panel_breakdown.txt
5. **Character Tracking**: Add `appears_in_panels` to Character model and populate after panel generation
6. **Global Panel Numbering**: Consider adding global panel number (or keep per-scene if preferred)
