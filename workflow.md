# Comic Generator Workflow

This document explains the complete workflow of the Comic Generator pipeline, which transforms text files (especially Project Gutenberg ebooks) into comic book format.

## Overview

The pipeline processes text through 7 sequential stages:

1. **Ingestion** - Parse and extract chapters from text file
2. **Character Extraction** - Identify characters using LLM
3. **Character Sheets** - Generate visual reference images for characters
4. **Scene Breakdown** - Decompose chapters into discrete scenes
5. **Panel Breakdown** - Convert scenes into comic panels
6. **Image Generation** - Create panel images with consistent character visuals
7. **Page Assembly** - Combine panels into comic pages with layouts

## Detailed Workflow

### Stage 1: Ingestion

**Purpose**: Parse the input text file and extract structured chapter data.

**Process**:
1. Read the text file (UTF-8 encoding)
2. Remove Project Gutenberg boilerplate (headers/footers between `*** START` and `*** END` markers)
3. Extract chapters by detecting chapter markers:
   - Matches patterns like "CHAPTER 1", "Chapter I", "BOOK 1", etc.
   - Supports both Arabic numerals (1, 2, 3) and Roman numerals (I, II, III)
   - If no chapter markers found, treats entire text as a single chapter
4. Create a `Book` object containing:
   - Book ID (derived from filename)
   - Title (inferred from first lines)
   - Author (inferred, defaults to "Unknown Author")
   - List of `Chapter` objects

**Output**: `Book` object stored in pipeline state

**State Update**: Stage set to "ingestion", index 0

---

### Stage 2: Character Extraction

**Purpose**: Identify and extract character information from the book.

**Process**:
1. Uses LLM (via OpenRouter API) to analyze the first 3 chapters
2. Extracts character information including:
   - Character names
   - Physical descriptions
   - Personality traits
   - Relationships
3. Creates `Character` objects for each identified character

**Output**: Dictionary of `Character` objects stored in pipeline state

**State Update**: Stage set to "characters", index = number of characters

**Note**: Only processes first 3 chapters to limit token usage while capturing main characters

---

### Stage 3: Character Sheets

**Purpose**: Generate visual reference images for each character to ensure consistency.

**Process**:
1. For each extracted character:
   - Generates a character reference image using image generation API
   - Uses the character's description and the specified art style
   - Saves image to `output/characters/{character_name}.png`
2. Stores image paths in state for later use during panel generation

**Output**: Character reference images saved to disk, paths stored in state

**State Update**: Stage set to "characters", index = number of character sheets generated

**Note**: Character sheets are used as visual references when generating panel images to maintain character consistency

---

### Stage 4: Scene Breakdown

**Purpose**: Break down chapters into discrete, actionable scenes.

**Process**:
1. For each chapter in the book:
   - Uses LLM to analyze chapter content
   - Identifies scene boundaries (location changes, time shifts, narrative breaks)
   - Extracts scene information:
     - Scene description/summary
     - Location
     - Characters present
     - Key dialogue or action
   - Creates `Scene` objects for each identified scene
2. Scenes are processed sequentially, with state saved after each chapter

**Output**: List of `Scene` objects stored in pipeline state

**State Update**: Stage set to "scenes", index = total number of scenes

**Note**: Each scene represents a single narrative unit that will be converted into one or more panels

---

### Stage 5: Panel Breakdown

**Purpose**: Convert scenes into individual comic panels.

**Process**:
1. For each scene:
   - Uses LLM to break down the scene into panels (default: 4 panels per scene)
   - For each panel, extracts:
     - Panel description (what to visualize)
     - Dialogue/text (if any)
     - Characters appearing in the panel
     - Visual composition details
   - Creates `Panel` objects for each panel
2. Panels are linked to their parent scene via `scene_id`

**Output**: List of `Panel` objects stored in pipeline state

**State Update**: Stage set to "panels", index = total number of panels

**Note**: The number of panels per scene is configurable (default: 4). Panels are the atomic units that will become images.

---

### Stage 6: Image Generation

**Purpose**: Generate visual images for each panel.

**Process**:
1. For each panel that doesn't have an image yet:
   - Retrieves character reference images for characters in the panel
   - Generates a prompt combining:
     - Panel description
     - Character visual references
     - Art style (e.g., "manga", "western comic")
     - Composition details
   - Calls image generation API to create the panel image
   - Saves image to `output/panels/{panel_id}.png`
   - Updates panel with image path
2. State is saved after each panel generation (allows resuming if interrupted)

**Output**: Panel images saved to disk, image paths stored in panel objects

**State Update**: Stage set to "images", index = number of panels with images

**Note**: Character reference images ensure visual consistency across panels. The same character looks the same in different panels.

---

### Stage 7: Page Assembly

**Purpose**: Combine panels into final comic pages using layout templates.

**Process**:
1. Groups panels into pages based on layout's `panel_count`:
   - `grid_2x2`: 4 panels per page
   - `grid_3x2`: 6 panels per page
   - `cinematic`: 3 panels per page
   - `single`: 1 panel per page
   - `dynamic`: 5 panels per page
2. For each page:
   - Creates a `Page` object with panel references
   - Uses layout template to position panels on the page
   - Renders the page image by compositing panel images according to layout
   - Saves final page image to `output/pages/page_{number}.png`
3. Pages are numbered sequentially

**Output**: Final comic page images saved to disk, `Page` objects stored in state

**State Update**: Stage set to "assembly", index = number of pages

**Note**: Only panels with generated images are included in pages. If image generation was interrupted, pages will only include completed panels.

---

## State Management

The pipeline maintains state throughout execution, allowing you to resume interrupted runs.

### State File Location

State files are saved to `output/state/{book_id}_state.json` where `book_id` is derived from the input filename.

### State Contents

The state file contains:
- `book`: The parsed Book object
- `characters`: Dictionary of Character objects
- `character_refs`: Dictionary mapping character names to image paths
- `scenes`: List of Scene objects
- `panels`: List of Panel objects
- `pages`: List of Page objects
- `current_stage`: Current pipeline stage
- `current_index`: Progress index for current stage

### State Persistence

State is automatically saved:
- After each stage completes
- After each chapter is processed (scene breakdown)
- After each panel image is generated (image generation)
- After each page is assembled (page assembly)

### Resuming from State

Use the `resume` command to continue from where you left off:

```bash
python main.py resume --state ./output/state/pride_and_prejudice_state.json
```

The pipeline will:
1. Load the saved state
2. Identify the last completed stage
3. Continue from the next stage
4. Skip already-completed work (e.g., won't regenerate existing character sheets or panel images)

---

## Command Workflows

### Full Pipeline

```bash
python main.py generate --input ./books/pride_and_prejudice.txt --style "manga" --layout grid_2x2
```

This runs all 7 stages sequentially:
1. Ingestion
2. Character Extraction
3. Character Sheets
4. Scene Breakdown
5. Panel Breakdown
6. Image Generation
7. Page Assembly

### Character Extraction Only

```bash
python main.py characters --input ./books/moby_dick.txt
```

This runs only stages 1-3:
1. Ingestion
2. Character Extraction
3. Character Sheets

Useful for:
- Testing character extraction
- Generating character references before full pipeline
- Reviewing characters before committing to full generation

### Resume from Checkpoint

```bash
python main.py resume --state ./output/state/pride_state.json
```

This:
1. Loads the saved state
2. Determines which stage was last completed
3. Continues from the next stage
4. Skips already-completed work

---

## Data Flow

```
Text File
    ↓
[Ingestion] → Book (chapters)
    ↓
[Character Extraction] → Characters (metadata)
    ↓
[Character Sheets] → Character Images
    ↓
[Scene Breakdown] → Scenes (from chapters)
    ↓
[Panel Breakdown] → Panels (from scenes)
    ↓
[Image Generation] → Panel Images (using character refs)
    ↓
[Page Assembly] → Comic Pages (from panels)
```

## Error Handling and Recovery

- **State Persistence**: State is saved frequently, so interruptions don't lose progress
- **Incremental Processing**: Each stage can be resumed independently
- **Skip Completed Work**: The pipeline checks for existing outputs and skips regeneration
- **API Failures**: If an API call fails, you can resume from the last saved state

## Output Structure

```
output/
├── characters/          # Character reference images
│   ├── character1.png
│   └── character2.png
├── panels/              # Individual panel images
│   ├── panel_001.png
│   └── panel_002.png
├── pages/               # Final comic pages
│   ├── page_1.png
│   └── page_2.png
└── state/               # Pipeline state files
    └── {book_id}_state.json
```

## Performance Considerations

- **Character Extraction**: Only processes first 3 chapters (limits token usage)
- **Incremental Processing**: Each stage processes items one at a time
- **State Saves**: Frequent state saves allow safe interruption and resumption
- **API Rate Limits**: The pipeline processes sequentially to respect API rate limits

## Limitations

- **Chapter Size**: Each chapter must fit within LLM context limits (~200k tokens for Claude Sonnet 4)
- **File Size**: Limited by available RAM (typically handles files up to several hundred MB)
- **Processing Time**: Full pipeline can take significant time depending on:
  - Number of chapters
  - Number of scenes/panels
  - API response times
  - Image generation time
