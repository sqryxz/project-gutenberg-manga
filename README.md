# Comic Generator

A modular Python pipeline that transforms Project Gutenberg texts into comics using LLM-powered scene decomposition and image generation via OpenRouter API.

## Overview

This project converts text files (especially Project Gutenberg ebooks) into comic book format by:

1. **Ingestion**: Parsing text files and extracting chapters
2. **Character Extraction**: Identifying characters and generating visual reference sheets
3. **Scene Breakdown**: Decomposing chapters into discrete scenes
4. **Panel Breakdown**: Converting scenes into comic panels
5. **Image Generation**: Creating panel images with consistent character visuals
6. **Page Assembly**: Combining panels into comic pages with layouts

## Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd manga-generator
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Set up environment variables:
```bash
cp .env.example .env
# Edit .env and add your OPENROUTER_API_KEY
```

## Configuration

Edit `config/settings.py` or set environment variables:

- `OPENROUTER_API_KEY`: Your OpenRouter API key (required)
- `MODELS`: LLM and image generation models
- `DEFAULTS`: Default layout, style, page size, etc.

## Usage

### Full Pipeline

Generate a complete comic from a text file:

```bash
python main.py generate --input ./books/pride_and_prejudice.txt --style "manga" --layout grid_2x2
```

### Character Extraction Only

Extract and generate character references:

```bash
python main.py characters --input ./books/moby_dick.txt
```

### Resume from Checkpoint

Resume a pipeline that was interrupted:

```bash
python main.py resume --state ./output/pride-and-prejudice/state/pride-and-prejudice_state.json
```

### CLI Options

- `--input`: Path to input text file (required for generate/characters)
- `--style`: Art style (default: "western comic")
- `--layout`: Layout name - see available layouts below (default: `5_feature_top`)
  - Note: For per-page layouts, use the Python API (see "Using Different Layouts Per Page" section)
- `--chapters`: Chapter range (e.g., "1-5") - not yet implemented
- `--verbose`: Enable verbose output
- `--state`: Path to state file (required for resume)

## Architecture

The pipeline follows a modular architecture:

- **models/**: Data models (Book, Chapter, Character, Scene, Panel, Page)
- **core/**: Core functionality (state management, OpenRouter client, prompts)
- **modules/**: Processing modules (ingestion, character extraction, scene/panel breakdown, image generation, page assembly)
- **layouts/**: Panel layout definitions
- **prompts/**: LLM prompt templates
- **output/**: Generated output (characters, panels, pages, state)

## State Management

The pipeline saves state after each stage, allowing you to resume interrupted runs. State files are saved to `output/{book_id}/state/{book_id}_state.json`.

## Layouts

Available layouts (all use percentage-based positioning):

- **5_feature_top** (default): Large panel on top, 4 smaller below - good for establishing shots
- **5_feature_bottom**: 4 panels on top, large panel at bottom - good for dramatic reveals
- **4_grid**: Classic 2x2 grid for balanced scenes
- **grid_2x2**: 4 panels in a 2×2 grid (standard dialogue) - alias for 4_grid
- **grid_3x2**: 6 panels in a 3×2 grid (dense action)
- **6_dramatic**: 6 varied panels for action sequences
- **3_vertical**: 3 stacked horizontal panels
- **cinematic**: 3 panels (1 wide top, 2 bottom) (establishing shots)
- **single**: 1 full-page panel (splash pages)
- **dynamic**: 5 panels (1 large top, 4 smaller bottom) (mixed emphasis) - alias for 5_feature_top
- **2_split**: Two large panels split vertically

### Using Different Layouts Per Page

You can specify different layouts for different pages in your comic. This is useful for creating visual variety, such as using splash pages for dramatic moments or cinematic layouts for establishing shots.

#### Option 1: Using a List of Layouts

Specify a list of layout names, one for each page:

```python
from pipeline import Pipeline

pipeline = Pipeline()
# ... run other stages ...

# Use different layouts for each page
pipeline.run_page_assembly(
    layout_per_page=["5_feature_top", "cinematic", "single", "4_grid"]
)
```

If you have more pages than layouts in the list, the last layout will be reused for remaining pages.

#### Option 2: Using a Function

Use a function to determine the layout based on page number:

```python
# Use 5_feature_top for first 5 pages, then cinematic for the rest
pipeline.run_page_assembly(
    layout_per_page=lambda page_num: "5_feature_top" if page_num <= 5 else "cinematic"
)

# Alternate between layouts
pipeline.run_page_assembly(
    layout_per_page=lambda page_num: "4_grid" if page_num % 2 == 0 else "cinematic"
)

# Use single layout for splash pages (pages 1, 10, 20, etc.)
pipeline.run_page_assembly(
    layout_per_page=lambda page_num: "single" if page_num % 10 == 1 else "grid_2x2"
)
```

#### Option 3: Single Layout (Default)

To use the same layout for all pages (default behavior):

```python
# Via CLI
python main.py generate --input book.txt --layout grid_2x2

# Or programmatically
pipeline.run_page_assembly(layout_name="grid_2x2")
```

**Note**: When using per-page layouts, the system will automatically group panels based on each layout's panel count. For example, if page 1 uses `grid_2x2` (4 panels) and page 2 uses `cinematic` (3 panels), the first 4 panels will go to page 1, and the next 3 panels will go to page 2.

## Output Structure

Each project (book) has its own folder structure to keep outputs organized:

```
output/
├── {book_id}/              # Project-specific folder (e.g., "dorian-gray")
│   ├── characters/         # Character reference images
│   ├── panels/             # Individual panel images
│   ├── pages/              # Assembled comic pages
│   └── state/              # Pipeline state files (JSON)
│       └── {book_id}_state.json
└── {another_book_id}/      # Another project's folder
    ├── characters/
    ├── panels/
    ├── pages/
    └── state/
```

The `book_id` is automatically derived from the input filename (e.g., `dorian-gray.txt` → `dorian-gray`).

## Development

### Running Tests

```bash
pytest tests/
```

### Project Structure

See `architecture.md` for detailed architecture documentation.

## Text Size Limits

The script can handle various text sizes with these constraints:

- **File Size**: Limited by available RAM (typically handles files up to several hundred MB)
- **Character Extraction**: Only processes the first 3 chapters
- **Chapter Size**: Each chapter must fit within LLM context limits:
  - Claude Sonnet 4: ~200k tokens (~1.5M characters) per chapter
  - GPT-4o: ~128k tokens (~960k characters) per chapter
- **Scene/Panel Processing**: Processes one scene/panel at a time (typically no issues)

**Recommended**: Most Project Gutenberg books (1-5 MB) work well. For very large books, consider processing specific chapter ranges.

## Requirements

- Python 3.8+
- OpenRouter API key
- Dependencies listed in `requirements.txt`

## License

[Add your license here]

## Contributing

[Add contribution guidelines here]
