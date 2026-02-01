# Storyboard Phase Implementation

## Overview

The storyboard phase has been successfully implemented as a new stage in the manga generation pipeline, inserted between Panel Breakdown and Image Generation. This phase creates visual storyboard pages with text descriptions, allowing for review and editing before committing to expensive image generation.

## Updated Pipeline Flow

```
Ingestion → Character Extraction → Character Sheets → Scene Breakdown → 
Panel Breakdown → **STORYBOARDING** → Image Generation → Page Assembly
```

## Files Modified/Created

### 1. New Module: `modules/storyboard.py`
Complete storyboard generation module with:
- Panel rendering with text descriptions
- Dialogue annotations with bubble type indicators
- Camera angle and character presence markers
- Action descriptions
- Visual storyboard page generation
- Text summary export
- Smart layout selector utility function

### 2. Updated: `core/state.py`
- Added `storyboard_pages` field to `PipelineState`
- Added `STAGE_ORDER` constant with storyboard stage

### 3. Updated: `pipeline.py`
- Added `run_storyboard()` method
- Integrated storyboard phase into `run_full()` method
- Updated all resume handlers to include storyboard stage
- Added checkpoint for reviewing storyboard before continuing

### 4. Updated: `main.py`
- Added `storyboard` CLI command for generating storyboards from existing state

## Usage

### Full Pipeline (Automatic)
The storyboard phase is now automatically included when running the full pipeline:

```bash
python3 main.py generate --input book.txt --layout grid_2x2
```

After panel breakdown completes, the pipeline will:
1. Generate storyboard pages
2. Export text summary
3. Pause for review (unless --non-interactive flag is used)
4. Continue to image generation upon user confirmation

### Standalone Storyboard Generation
Generate storyboard from existing panel breakdown state:

```bash
python3 main.py storyboard --state output/book-name/state/book-name_state.json --layout grid_2x2
```

Options:
- `--state PATH`: Path to pipeline state file (required)
- `--layout TEXT`: Layout template name (optional)
- `--no-text`: Skip text summary export (optional)

### Resume from Storyboard Stage
If you paused at the storyboard review checkpoint:

```bash
python3 main.py resume --state output/book-name/state/book-name_state.json
```

## Output Structure

```
output/{book_id}/
├── characters/
│   └── *.png
├── storyboard/                    # NEW
│   ├── storyboard_page_1.png
│   ├── storyboard_page_2.png
│   ├── storyboard_page_3.png
│   └── storyboard_summary.txt     # Text export
├── panels/
│   └── *.png
├── pages/
│   └── *.png
└── state/
    └── {book_id}_state.json
```

## Storyboard Features

Each storyboard panel displays:
- **Panel ID and Camera Angle**: `[ch1_s2_p3] • CLOSE-UP`
- **Characters Present**: List of characters in the panel
- **Action**: Panel action description
- **Visual Description**: Detailed description of what should be in the image
- **Dialogue Section**: All dialogue with bubble type indicators (💬 speech, 💭 thought, 📢 shout, 🤫 whisper, 📖 narration)
- **Sound Effects**: SFX annotations

## Advanced Usage

### Using Smart Layout Selector

```python
from pipeline import Pipeline
from modules.storyboard import smart_layout_selector

pipeline = Pipeline({})
pipeline.resume("output/book/state/book_state.json")
pipeline.run_storyboard(layout_selector=smart_layout_selector)
```

### Custom Layout Selector

```python
def my_layout_selector(remaining_panels, page_number):
    """Custom layout selection logic."""
    if len(remaining_panels) == 1:
        return "single"
    elif len(remaining_panels) >= 6:
        return "grid_3x2"
    else:
        return "grid_2x2"

pipeline.run_storyboard(layout_selector=my_layout_selector)
```

## Configuration

Storyboard styling can be customized via `STORYBOARD_CONFIG` in `modules/storyboard.py`:

```python
STORYBOARD_CONFIG = {
    "page_size": (1200, 1800),
    "background_color": (255, 255, 255),
    "panel_border_color": (0, 0, 0),
    "panel_border_width": 2,
    "panel_fill_color": (245, 245, 245),
    # ... more styling options
}
```

## Benefits

1. **Cost Savings**: Review and iterate on panel descriptions before generating expensive images
2. **Early Feedback**: See the complete manga structure without waiting for image generation
3. **Editable**: Make changes to panel descriptions, layouts, and dialogue before committing
4. **Fast Preview**: Generate storyboards quickly to verify pacing and flow
5. **Text Export**: Get a readable text summary for script review

## Testing

All code has been verified:
- ✅ Syntax validation passed
- ✅ Import tests successful
- ✅ CLI commands registered correctly
- ✅ Stage order updated properly

## Next Steps

To use the storyboard feature:

1. Run the pipeline as normal or resume from an existing state
2. Review the generated storyboard pages in `output/{book_id}/storyboard/`
3. Review the text summary at `output/{book_id}/storyboard/storyboard_summary.txt`
4. Make any necessary edits to the state file if changes are needed
5. Continue to image generation when satisfied

## Example Workflow

```bash
# Generate up to storyboard
python3 main.py generate --input dorian-gray.txt

# Review storyboard output
open output/dorian-gray/storyboard/storyboard_page_1.png

# Make edits if needed (edit state file)
# ...

# Continue from storyboard
python3 main.py resume --state output/dorian-gray/state/dorian-gray_state.json
```
