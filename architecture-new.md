# Manga Generator Architecture Document

## Overview

This document describes the architecture and flow of the manga/comic generator system that transforms text files (especially Project Gutenberg ebooks) into comic book format. The system uses LLM-powered scene decomposition and AI image generation via OpenRouter API to create a complete comic book pipeline.

## System Architecture

### High-Level Flow

```
Text File → Ingestion → Character Extraction → Character Sheets → Scene Breakdown → 
Panel Breakdown → Image Generation → Page Assembly → Comic Pages
```

The system is organized into a modular pipeline with 7 distinct phases, each transforming the data from one representation to the next. State is persisted after each phase, allowing for resume capability and incremental processing.

## Pipeline Phases

### Phase 1: Ingestion (`modules/ingestion.py`)

**Purpose**: Parse input text file and extract structured chapters.

**Input**: Plain text file (typically Project Gutenberg format)

**Process**:
1. Reads text file from disk
2. Removes Project Gutenberg header/footer boilerplate (looks for `*** START` and `*** END` markers)
3. Extracts chapters using regex pattern matching:
   - Pattern: `(CHAPTER|Chapter|BOOK|Book)\s+([IVXLCDM\d]+)[\s:]*([^\n]*)`
   - Supports both Roman numerals (I, II, III) and Arabic numerals (1, 2, 3)
   - If no chapter markers found, treats entire text as single chapter
4. Infers title from first lines of text (heuristic-based)
5. Generates book ID from filename

**Output**: `Book` object containing:
- `id`: Book identifier (derived from filename)
- `title`: Book title
- `author`: Author name (defaults to "Unknown Author")
- `chapters`: List of `Chapter` objects

**Chapter Object**:
- `id`: Chapter identifier (e.g., "ch1", "ch2")
- `number`: Chapter number (integer)
- `title`: Chapter title (extracted from marker)
- `content`: Full chapter text content

**Key Functions**:
- `ingest(file_path: str) -> Book`: Main entry point
- `clean_gutenberg_headers(text: str) -> str`: Removes boilerplate
- `extract_chapters(text: str) -> list[Chapter]`: Extracts and structures chapters

---

### Phase 2: Character Extraction (`modules/character_ref.py`)

**Purpose**: Identify and extract character information from the text using LLM.

**Input**: `Book` object (specifically first 3 chapters)

**Process**:
1. Concatenates first 3 chapters into a single text block
2. Uses LLM (Claude Sonnet 4) to extract character information via prompt (`prompts/character_extraction.txt`)
3. LLM returns JSON array of character objects
4. Parses JSON response (handles markdown code blocks if present)
5. Validates and filters character data

**Output**: List of `Character` objects stored in pipeline state

**Character Object**:
- `name`: Character name
- `description`: Textual description of character
- `visual_description`: Detailed visual description for image generation
- `first_appearance_chapter`: Chapter number where character first appears (defaults to 1)
- `appears_in_panels`: Optional list of panel IDs (populated later)

**LLM Prompt**: Includes chapter content and requests structured character data extraction

**Key Functions**:
- `extract_characters(book: Book, client: OpenRouterClient) -> list[Character]`

---

### Phase 3: Character Sheets (`modules/character_ref.py`)

**Purpose**: Generate visual reference images for each character.

**Input**: List of `Character` objects

**Process**:
1. For each character, builds image generation prompt:
   - Format: "Full body character reference sheet, neutral pose, front view"
   - Includes character name and visual description
   - Includes art style (from config: "manga", "western comic", etc.)
2. Calls image generation API (OpenRouter) with prompt
3. Saves generated image to `{output_dir}/characters/{character_name}.png`
4. Stores image path in state's `character_refs` dictionary

**Output**: PNG image files for each character

**Art Style**: Configurable via pipeline config (default: "western comic")

**Key Functions**:
- `generate_character_sheet(character: Character, style: str, client: OpenRouterClient, output_base_dir: str) -> str`

---

### Phase 4: Scene Breakdown (`modules/scene_breakdown.py`)

**Purpose**: Decompose chapters into discrete scenes using LLM.

**Input**: `Chapter` objects and `Character` dictionary

**Process**:
1. For each chapter:
   - Loads scene breakdown prompt (`prompts/scene_breakdown.txt`)
   - Formats prompt with chapter content and available character names
   - Calls LLM (Claude Sonnet 4) to break chapter into scenes
   - Parses JSON response (handles markdown code blocks)
   - Validates character names against known characters
2. Creates `Scene` objects from LLM response

**Output**: List of `Scene` objects

**Scene Object**:
- `id`: Scene identifier (e.g., "ch1_s1", "ch1_s2")
- `chapter_id`: Parent chapter identifier
- `sequence`: Scene number within chapter (starting from 1)
- `summary`: Brief summary of scene
- `location`: Where scene takes place
- `characters_present`: List of character names appearing in scene
- `mood`: Emotional tone/atmosphere
- `source_text`: Excerpt from chapter representing this scene

**LLM Prompt**: Asks LLM to identify distinct narrative moments, location changes, and scene boundaries

**Key Functions**:
- `breakdown_chapter(chapter: Chapter, characters: dict[str, Character], client: OpenRouterClient) -> list[Scene]`

---

### Phase 5: Panel Breakdown (`modules/panel_breakdown.py`)

**Purpose**: Convert scenes into comic panels with dialogue, visual descriptions, and camera angles.

**Input**: `Scene` objects

**Process**:
1. For each scene:
   - Estimates panel count dynamically (default) or uses fixed count:
     - **Dynamic estimation**: Based on word count (50 words per panel) and dialogue count
     - Returns value between 3 and 8 panels
     - Formula: `max(3, min(8, word_count // 50))` + 1 if heavy dialogue
   - Loads panel breakdown prompt (`prompts/panel_breakdown.txt`)
   - Formats prompt with scene data and panel count
   - Calls LLM (Claude Sonnet 4) with system message about manga storyboard expertise
   - Parses JSON response containing panel array
   - Normalizes dialogue format (supports both structured and legacy formats)
   - Normalizes sound effects format
2. Creates `Panel` objects with assigned global panel numbers

**Output**: List of `Panel` objects

**Panel Object**:
- `id`: Panel identifier (e.g., "ch1_s1_p1")
- `scene_id`: Parent scene identifier
- `sequence`: Panel number within scene (starting from 1)
- `panel_number`: Global panel number across all scenes
- `description`: Detailed visual description (30-60 words) for image generation
- `dialogue`: List of dialogue dictionaries, each containing:
  - `character`: Character name
  - `text`: Dialogue text
  - `emotion`: One of: neutral, happy, sad, angry, shocked, worried, excited, scared
  - `bubble_type`: One of: speech, thought, shout, whisper, narration
- `camera_angle`: One of: close-up, medium, wide, extreme-wide, bird-eye, worm-eye
- `characters`: List of character names visible in panel
- `action`: Brief description of action/event
- `sound_effects`: Optional list of sound effect dictionaries or strings
- `image_path`: Path to generated panel image (set later)

**Panel Count Estimation**:
- **Dynamic** (default): Estimates based on content complexity
- **Fixed**: Uses `panels_per_scene` config value (default: 5)

**LLM Prompt**: Instructs LLM on manga storytelling rules (establishing shots, close-ups for emotion, varying angles, visual storytelling over dialogue)

**Key Functions**:
- `breakdown_scene(scene: Scene, panel_count: int, client: OpenRouterClient) -> list[Panel]`
- `_estimate_panel_count(scene: Scene) -> int`: Dynamic panel count estimation

---

### Phase 6: Image Generation (`modules/panel_generator.py`)

**Purpose**: Generate visual images for each panel using character references for consistency.

**Input**: `Panel` objects and `Character` dictionary (for visual references)

**Process**:
1. For each panel without an image_path:
   - Builds image generation prompt:
     - Includes panel description
     - Includes visual descriptions of all characters present in panel
     - Includes art style
   - Loads panel image prompt template (`prompts/panel_image.txt`)
   - Formats prompt with panel and character data
   - Calls image generation API (OpenRouter) with model and size (1024x1024)
   - Saves generated image to `{output_dir}/panels/{panel_id}.png`
   - Updates panel's `image_path` field
   - Adds delay between requests (configurable, default 2.0s) to avoid rate limiting

**Output**: PNG image files for each panel

**Character Consistency**: Panel prompts include visual descriptions from character references to maintain consistent character appearance

**API Configuration**:
- Model: From `config.settings.MODELS["image"]`
- Size: "1024x1024"
- Delay: Configurable delay between requests (default: 2.0s)

**Key Functions**:
- `generate_panel_image(panel: Panel, character_refs: dict[str, Character], style: str, client: OpenRouterClient, output_base_dir: str) -> str`
- `build_image_prompt(panel: Panel, character_refs: dict[str, Character], style: str) -> str`

**Dry Run Support**: Pipeline includes `dryrun_image_generation()` to calculate API calls required before actual generation

---

### Phase 7: Page Assembly (`modules/page_assembler.py`)

**Purpose**: Combine panels into comic pages using layout templates and add dialogue bubbles.

**Input**: `Panel` objects (with image paths) and layout configuration

**Process**:
1. **Panel Grouping**: Groups panels into pages based on layout's panel capacity
2. **Page Creation**: Creates `Page` objects:
   - `id`: Page identifier (e.g., "page_1")
   - `number`: Sequential page number
   - `panel_ids`: List of panel IDs on this page
   - `layout_name`: Name of layout template used
   - `image_path`: Path to final rendered page image
3. **Layout Application**: For each page:
   - Gets layout template by name from `layouts` module
   - Gets panel positions from layout (x, y, width, height for each panel)
   - Creates blank page image (white background, configurable size)
4. **Panel Rendering**: For each panel on page:
   - Loads panel image from disk
   - Resizes panel image to fill exact panel box:
     - Uses crop-to-fit strategy to maintain aspect ratio
     - Calculates scaling to cover target area
     - Crops excess if image doesn't match target ratio exactly
   - Pastes panel at calculated position on page
5. **Dialogue Bubbles**: Adds dialogue bubbles to panels:
   - **Positioning**: Centers bubbles horizontally in panel, stacks vertically from top
   - **Text Wrapping**: Wraps text to fit within bubble width (max 70% of panel width or 400px)
   - **Bubble Rendering**:
     - Rounded rectangle bubbles (corner radius: 15px)
     - Semi-transparent white fill (alpha: 220/255 ≈ 86% opacity)
     - Black outline (2px width)
     - Padding: 12px
   - **Font**: Attempts to use system fonts (Helvetica/Arial), falls back to default
   - **Text Positioning**: Centers text within bubble
   - **Multiple Bubbles**: Stacks bubbles with 15px spacing between them
   - Currently only supports standard speech bubbles (does not differentiate by `bubble_type` or `emotion`)

**Output**: PNG image files for each page

**Layout System**: 
- Layout templates define panel positions as percentages of page size
- Positions include x1, y1, x2, y2 coordinates (0-100%)
- System converts percentages to pixel coordinates with margins/gutters
- Available layouts: `grid_2x2`, `grid_3x2`, `cinematic`, `single`, `dynamic`, `4_grid`, `5_feature_top`, `5_feature_bottom`, `6_dramatic`
- Layout can be:
  - Single layout for all pages (via `layout_name` parameter)
  - Per-page layouts (via `layout_per_page` parameter: list or function)

**Page Size**: Configurable via config (default: likely 1200x1800 or similar manga page size)

**Key Functions**:
- `assemble_page(panels: list[Panel], layout_name: str, page_number: int) -> Page`: Creates page object
- `render_page(page: Page, panels: list[Panel], layout: BaseLayout, page_size: tuple) -> Image.Image`: Renders page with panels
- `add_dialogue_bubbles(image: Image.Image, panel: Panel, position: dict) -> Image.Image`: Adds dialogue bubbles to panel
- `wrap_text(text: str, font, max_width: int, draw: ImageDraw.Draw) -> list[str]`: Text wrapping utility
- `save_page(page: Page, image: Image.Image, output_base_dir: str) -> str`: Saves rendered page

**Current Limitations**:
- Dialogue bubbles are all the same style (rounded rectangles, white fill, black outline)
- Does not differentiate between `bubble_type` (speech, thought, shout, whisper, narration)
- Does not vary appearance based on `emotion` field
- Does not render sound effects
- Bubble positioning is simple (stacked from top, centered)

---

## Data Models

### Core Models (`models/`)

**Book** (`models/book.py`):
```python
class Book(BaseModel):
    id: str
    title: str
    author: str
    chapters: list[Chapter]
```

**Chapter** (`models/book.py`):
```python
class Chapter(BaseModel):
    id: str  # e.g., "ch1"
    number: int
    title: str
    content: str
```

**Character** (`models/character.py`):
```python
class Character(BaseModel):
    name: str
    description: str
    visual_description: str
    first_appearance_chapter: int
    appears_in_panels: Optional[list[str]] = None
```

**Scene** (`models/scene.py`):
```python
class Scene(BaseModel):
    id: str  # e.g., "ch1_s1"
    chapter_id: str
    sequence: int
    summary: str
    location: str
    characters_present: list[str]
    mood: str
    source_text: str
```

**Panel** (`models/panel.py`):
```python
class Panel(BaseModel):
    id: str  # e.g., "ch1_s1_p1"
    scene_id: str
    sequence: int  # Within scene
    panel_number: Optional[int]  # Global across all scenes
    description: str  # Visual description for image gen
    dialogue: list[dict]  # List of dialogue dicts
    camera_angle: str  # close-up | medium | wide | etc.
    characters: list[str]
    action: str
    sound_effects: Optional[list[dict]] = None
    image_path: Optional[str] = None
```

**Page** (`models/page.py`):
```python
class Page(BaseModel):
    id: str  # e.g., "page_1"
    number: int
    panel_ids: list[str]
    layout_name: str
    image_path: Optional[str] = None
```

### Dialogue Structure

Dialogue in panels is stored as a list of dictionaries:
```python
{
    "character": "Character Name",
    "text": "Dialogue text",
    "emotion": "neutral" | "happy" | "sad" | "angry" | "shocked" | "worried" | "exciting" | "scared",
    "bubble_type": "speech" | "thought" | "shout" | "whisper" | "narration"
}
```

### Sound Effects Structure

Sound effects can be:
- Simple strings: `"SLAM"`
- Dictionaries: `{"text": "CRASH", "intensity": "loud"}`

---

## Layout System

### Architecture (`layouts/`)

The layout system uses a template-based approach:

1. **Layout Templates** (`layouts/templates.py`):
   - `LayoutTemplate` dataclass defines panel positions as percentages
   - `PanelPosition` dataclass stores x1, y1, x2, y2 coordinates (0-100%)
   - `MANGA_LAYOUTS` dictionary contains all available layouts
   - Each layout has:
     - `name`: Layout identifier
     - `description`: Human-readable description
     - `panel_count`: Number of panels in layout
     - `positions`: List of `PanelPosition` objects

2. **Layout Adapter** (`layouts/base.py`):
   - `BaseLayout` abstract base class defines interface
   - `TemplateLayoutAdapter` adapts `LayoutTemplate` to `BaseLayout` interface
   - `get_panel_positions(page_size: tuple) -> list[dict]`: Returns list of dictionaries with x, y, width, height in pixels

3. **Layout Factory** (`layouts/__init__.py`):
   - `get_layout(name: str) -> BaseLayout`: Factory function to get layout by name

### Layout Coordinate System

- Positions are defined as percentages of page size (0-100%)
- System adds margins/gutters (default: 40px) when converting to pixels
- Formula: `pixel = gutter + (percentage / 100) * (page_size - 2*gutter)`

### Available Layouts

- `grid_2x2`: 4 panels in 2x2 grid (balanced scenes)
- `grid_3x2`: 6 panels in 3x2 grid (dense action)
- `cinematic`: 3 panels (1 wide top, 2 bottom) (establishing shots)
- `single`: 1 full-page panel (splash pages)
- `dynamic`: 5 panels (1 large top, 4 smaller bottom) (mixed emphasis)
- `4_grid`: Same as grid_2x2
- `5_feature_top`: Large panel on top, 4 smaller below (establishing shots)
- `5_feature_bottom`: 4 panels on top, large panel at bottom (dramatic reveals)
- `6_dramatic`: 6 panels with varied sizes (dramatic pacing)

---

## Speech Bubble System

### Current Implementation (`modules/page_assembler.py`)

The dialogue bubble system is currently basic:

**Implementation Details**:
- Function: `add_dialogue_bubbles(image: Image.Image, panel: Panel, position: dict) -> Image.Image`
- **Bubble Style**: All bubbles are identical
  - Shape: Rounded rectangle (corner radius: 15px)
  - Fill: Semi-transparent white (alpha: 220/255 ≈ 86% opacity)
  - Outline: Black, 2px width
  - Padding: 12px internal padding
- **Text Wrapping**: 
  - Wraps text to fit within bubble width
  - Max bubble width: 70% of panel width or 400px (whichever is smaller)
  - Uses font measurement to calculate line breaks
- **Positioning**:
  - Centers bubbles horizontally within panel
  - Stacks vertically from top with 15px spacing
  - Starts 15px from top of panel
  - Ensures bubbles stay within panel bounds
- **Font**: Attempts system fonts (Helvetica/Arial), falls back to default
- **Text Centering**: Centers text both horizontally and vertically within bubble

**Limitations**:
1. **No Bubble Type Differentiation**: All dialogue uses same bubble style
   - Does not render thought bubbles (cloudy shapes, different style)
   - Does not render shout bubbles (jagged/spiky outlines)
   - Does not render whisper bubbles (dotted/dashed outlines)
   - Does not render narration boxes (rectangles, different positioning)
2. **No Emotion-Based Styling**: Does not vary bubble appearance based on emotion
   - Could vary color, outline style, or bubble shape
3. **No Sound Effects Rendering**: Sound effects are stored but not rendered on page
4. **Simple Positioning**: Does not avoid overlapping with characters or important visual elements
   - Does not consider panel composition when placing bubbles
5. **No Tail/Pointer**: Speech bubbles do not have tails pointing to characters

**Data Available but Unused**:
- Panel dialogue includes `bubble_type` field (speech, thought, shout, whisper, narration)
- Panel dialogue includes `emotion` field (neutral, happy, sad, angry, etc.)
- Panel includes `sound_effects` field (list of sound effect strings/dicts)

---

## State Management

### State Object (`core/state.py`)

The `PipelineState` class maintains the entire pipeline state:

```python
class PipelineState(BaseModel):
    book: Optional[Book] = None
    characters: dict[str, Character] = {}
    character_refs: dict[str, str] = {}  # Character name -> image path
    scenes: list[Scene] = []
    panels: list[Panel] = []
    pages: list[Page] = []
    current_stage: str = "ingestion"  # ingestion | characters | scenes | panels | images | assembly
    current_index: int = 0
```

### State Persistence

- **Save**: `state.save(path: str)` - Serializes state to JSON file
- **Load**: `PipelineState.load(path: str)` - Deserializes state from JSON file
- **File Location**: `{project_output_dir}/state/{book_id}_state.json`

### State Updates

State is saved automatically:
- After each pipeline phase completes
- After each chapter is processed (scene breakdown)
- After each panel image is generated (image generation)
- After each page is assembled (page assembly)

### Resume Capability

The pipeline can resume from any saved state:
- `Pipeline.resume(state_path: str, max_chapters: int = None)`
- Determines last completed stage from `current_stage` field
- Continues from next stage
- Skips already-completed work (e.g., won't regenerate existing images)

---

## Output Structure

### Directory Structure

```
output/{book_id}/
├── characters/
│   ├── {character_name}.png
│   └── ...
├── panels/
│   ├── {panel_id}.png
│   └── ...
├── pages/
│   ├── page_1.png
│   └── ...
└── state/
    └── {book_id}_state.json
```

### File Naming

- Characters: `{character_name}.png` (sanitized filename)
- Panels: `{panel_id}.png` (e.g., "ch1_s1_p1.png")
- Pages: `page_{number}.png` (e.g., "page_1.png")
- State: `{book_id}_state.json`

---

## API Integration

### OpenRouter Client (`core/openrouter_client.py`)

The system uses OpenRouter API for:
1. **LLM Calls**: Text generation (Claude Sonnet 4)
   - Character extraction
   - Scene breakdown
   - Panel breakdown
2. **Image Generation**: Image generation API
   - Character sheet generation
   - Panel image generation

**Configuration**:
- API Key: `OPENROUTER_API_KEY` environment variable
- Models: Defined in `config/settings.py` (`MODELS` dictionary)
- Rate Limiting: Configurable delay between image generation requests (default: 2.0s)

---

## Pipeline Orchestration (`pipeline.py`)

The `Pipeline` class orchestrates all phases:

**Methods**:
- `run_ingestion(file_path: str)`
- `run_character_extraction()`
- `run_character_sheets()`
- `run_scene_breakdown(chapter_range: tuple = None)`
- `run_panel_breakdown()`
- `dryrun_image_generation() -> dict`
- `run_panel_generation()`
- `run_page_assembly(layout_name: str = None, layout_per_page: list|function = None)`
- `run_full(file_path: str, layout: str = None)` - Runs all phases sequentially
- `resume(state_path: str, max_chapters: int = None)` - Resumes from saved state

**Configuration**:
- Art style: `config.get("style", "western comic")`
- Layout: `config.get("layout", "5_feature_top")`
- Page size: `config.get("page_size", DEFAULTS["page_size"])`
- Non-interactive mode: `config.get("non_interactive", False)`

**Checkpoints**: After each phase, prompts user to continue (unless non-interactive mode)

---

## Key Design Decisions

1. **Modular Pipeline**: Each phase is independent and can be run separately
2. **State Persistence**: Full state saved after each phase for resume capability
3. **Incremental Processing**: Skips already-completed work (e.g., existing images)
4. **Dynamic Panel Estimation**: Automatically estimates panel count based on content complexity
5. **Character Consistency**: Uses character reference sheets to maintain visual consistency
6. **Flexible Layouts**: Supports per-page layout selection via function or list
7. **Crop-to-Fit Panel Rendering**: Maintains aspect ratio while filling panel boxes exactly

---

## Areas for Improvement (Layout & Speech Bubbles)

### Layout System

**Current Limitations**:
- Fixed panel positions (no dynamic adjustment)
- No consideration of panel content when choosing layouts
- No gutter/spacing customization per layout
- No support for irregular/non-rectangular panels
- Limited layout variety

**Potential Improvements**:
- Content-aware layout selection (e.g., action scenes → dynamic layouts, dialogue scenes → grid layouts)
- Dynamic panel sizing based on importance (close-ups get larger panels)
- Support for overlapping panels or panels that break grid boundaries
- Gutter/spacing customization
- More layout templates (9-panel grid, diagonal splits, etc.)

### Speech Bubble System

**Current Limitations** (as described in Speech Bubble System section):
1. All bubbles identical (no type differentiation)
2. No emotion-based styling
3. No sound effects rendering
4. Simple positioning (doesn't avoid visual elements)
5. No bubble tails/pointers

**Potential Improvements**:
1. **Bubble Type Rendering**:
   - Thought bubbles: Cloudy/rounded shape, different outline style
   - Shout bubbles: Jagged/spiky outline, larger text
   - Whisper bubbles: Dotted/dashed outline, smaller text
   - Narration boxes: Rectangular boxes, different positioning (often top/bottom of panel)
2. **Emotion-Based Styling**:
   - Angry: Red tint, thicker outline, larger size
   - Happy: Bright colors, rounded shape
   - Sad: Blue tint, softer edges
   - Shocked: Large size, jagged edges
3. **Sound Effects Rendering**:
   - Large, stylized text
   - Dynamic positioning (action lines, impact points)
   - Multiple font styles based on intensity
4. **Smart Positioning**:
   - Detect character faces (if possible) and position bubbles near them
   - Avoid important visual elements
   - Use tail/pointer to connect bubble to speaker
   - Consider reading order (top-left to bottom-right)
5. **Bubble Tail/Pointer**:
   - Small triangle/pointer indicating speaker
   - Curved path from bubble to character
   - Different tail styles per bubble type

---

## Entry Points

### CLI (`main.py`)

Commands:
- `python main.py generate --input {file} --style {style} --layout {layout}`: Full pipeline
- `python main.py characters --input {file}`: Character extraction only
- `python main.py resume --state {state_file}`: Resume from state

### Python API

```python
from pipeline import Pipeline

config = {"style": "manga", "layout": "grid_2x2"}
pipeline = Pipeline(config)
pipeline.run_full("input.txt")
```

---

This architecture document provides a comprehensive overview of the manga generator system, with special focus on the layout and speech bubble systems to enable informed brainstorming for improvements.
