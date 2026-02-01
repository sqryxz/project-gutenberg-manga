"""
Storyboard generation module.

Creates visual storyboard pages with:
- Panel layouts (empty boxes with text descriptions)
- Dialogue annotations
- Camera angle indicators
- Character presence markers
"""

from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
from models import Panel, Page
from layouts import get_layout
from typing import Optional, Callable
import textwrap


# ============================================================================
# CONFIGURATION
# ============================================================================

STORYBOARD_CONFIG = {
    "page_size": (1200, 1800),
    "background_color": (255, 255, 255),
    "panel_border_color": (0, 0, 0),
    "panel_border_width": 2,
    "panel_fill_color": (245, 245, 245),  # Light gray
    
    # Text styling (original size)
    "description_font_size": 14,
    "dialogue_font_size": 12,
    "metadata_font_size": 10,
    
    # Colors
    "description_color": (30, 30, 30),
    "dialogue_color": (0, 80, 160),       # Blue for dialogue
    "character_color": (120, 60, 0),       # Brown for character names
    "camera_color": (100, 100, 100),       # Gray for metadata
    "action_color": (160, 0, 80),          # Magenta for action
    
    # Spacing (original size)
    "text_padding": 10,
    "section_spacing": 8,
}


# ============================================================================
# FONT HANDLING
# ============================================================================

def get_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Load font with fallback to default."""
    font_names = [
        "Helvetica-Bold" if bold else "Helvetica",
        "Arial Bold" if bold else "Arial",
        "DejaVuSans-Bold" if bold else "DejaVuSans",
    ]
    
    for font_name in font_names:
        try:
            return ImageFont.truetype(font_name, size)
        except OSError:
            continue
    
    return ImageFont.load_default()


# ============================================================================
# TEXT UTILITIES
# ============================================================================

def wrap_text_to_width(
    text: str, 
    font: ImageFont.FreeTypeFont, 
    max_width: int,
    draw: ImageDraw.Draw
) -> list[str]:
    """Wrap text to fit within pixel width."""
    words = text.split()
    lines = []
    current_line = []
    
    for word in words:
        test_line = ' '.join(current_line + [word])
        bbox = draw.textbbox((0, 0), test_line, font=font)
        width = bbox[2] - bbox[0]
        
        if width <= max_width:
            current_line.append(word)
        else:
            if current_line:
                lines.append(' '.join(current_line))
            current_line = [word]
    
    if current_line:
        lines.append(' '.join(current_line))
    
    return lines


def calculate_text_height(lines: list[str], font: ImageFont.FreeTypeFont, draw: ImageDraw.Draw) -> int:
    """Calculate total height for wrapped text."""
    if not lines:
        return 0
    
    line_height = draw.textbbox((0, 0), "Ay", font=font)[3]
    return len(lines) * (line_height + 2)


# ============================================================================
# PANEL RENDERING
# ============================================================================

def render_storyboard_panel(
    draw: ImageDraw.Draw,
    panel: Panel,
    position: dict,
    config: dict = STORYBOARD_CONFIG
) -> None:
    """
    Render a single storyboard panel with text content.
    
    Args:
        draw: PIL ImageDraw object
        panel: Panel data
        position: {"x": int, "y": int, "width": int, "height": int}
        config: Styling configuration
    """
    x, y = position["x"], position["y"]
    w, h = position["width"], position["height"]
    
    # Draw panel border and fill
    draw.rectangle(
        [x, y, x + w, y + h],
        fill=config["panel_fill_color"],
        outline=config["panel_border_color"],
        width=config["panel_border_width"]
    )
    
    # Calculate text area
    padding = config["text_padding"]
    text_x = x + padding
    text_y = y + padding
    text_width = w - (padding * 2)
    text_height = h - (padding * 2)
    
    # Load fonts
    desc_font = get_font(config["description_font_size"])
    dialogue_font = get_font(config["dialogue_font_size"])
    meta_font = get_font(config["metadata_font_size"])
    meta_font_bold = get_font(config["metadata_font_size"], bold=True)
    
    current_y = text_y
    spacing = config["section_spacing"]
    
    # --- Panel ID and Camera Angle ---
    meta_text = f"[{panel.id}] • {panel.camera_angle.upper()}"
    draw.text(
        (text_x, current_y),
        meta_text,
        font=meta_font_bold,
        fill=config["camera_color"]
    )
    current_y += draw.textbbox((0, 0), meta_text, font=meta_font_bold)[3] + spacing
    
    # --- Characters Present ---
    if panel.characters:
        char_text = f"Characters: {', '.join(panel.characters)}"
        char_lines = wrap_text_to_width(char_text, meta_font, text_width, draw)
        for line in char_lines:
            draw.text((text_x, current_y), line, font=meta_font, fill=config["character_color"])
            current_y += draw.textbbox((0, 0), line, font=meta_font)[3] + 2
        current_y += spacing
    
    # --- Action ---
    if panel.action:
        action_text = f"ACTION: {panel.action}"
        action_lines = wrap_text_to_width(action_text, meta_font, text_width, draw)
        for line in action_lines:
            draw.text((text_x, current_y), line, font=meta_font, fill=config["action_color"])
            current_y += draw.textbbox((0, 0), line, font=meta_font)[3] + 2
        current_y += spacing
    
    # --- Visual Description ---
    desc_lines = wrap_text_to_width(panel.description, desc_font, text_width, draw)
    
    # Calculate remaining space for description
    remaining_height = (y + h - padding) - current_y
    dialogue_height_estimate = _estimate_dialogue_height(panel.dialogue, dialogue_font, text_width, draw, config)
    available_for_desc = remaining_height - dialogue_height_estimate - spacing * 2
    
    # Truncate description if needed
    line_height = draw.textbbox((0, 0), "Ay", font=desc_font)[3] + 2
    max_desc_lines = max(2, int(available_for_desc / line_height))
    
    if len(desc_lines) > max_desc_lines:
        desc_lines = desc_lines[:max_desc_lines - 1]
        desc_lines[-1] = desc_lines[-1][:50] + "..."
    
    for line in desc_lines:
        draw.text((text_x, current_y), line, font=desc_font, fill=config["description_color"])
        current_y += line_height
    
    current_y += spacing
    
    # --- Dialogue Section ---
    if panel.dialogue:
        # Draw separator line
        draw.line(
            [(text_x, current_y), (text_x + text_width, current_y)],
            fill=config["dialogue_color"],
            width=1
        )
        current_y += spacing
        
        # Draw dialogue header
        draw.text(
            (text_x, current_y),
            "DIALOGUE:",
            font=meta_font_bold,
            fill=config["dialogue_color"]
        )
        current_y += draw.textbbox((0, 0), "DIALOGUE:", font=meta_font_bold)[3] + 4
        
        # Render each dialogue entry
        for dialogue in panel.dialogue:
            if current_y > y + h - padding - 20:
                draw.text((text_x, current_y), "...", font=dialogue_font, fill=config["dialogue_color"])
                break
            
            current_y = _render_dialogue_entry(
                draw, dialogue, text_x, current_y, text_width,
                dialogue_font, meta_font, config
            )
    
    # --- Sound Effects ---
    if panel.sound_effects:
        sfx_text = "SFX: " + ", ".join(
            s if isinstance(s, str) else s.text if hasattr(s, 'text') else s.get("text", "")
            for s in panel.sound_effects
        )
        if current_y < y + h - padding - 15:
            draw.text(
                (text_x, y + h - padding - 15),
                sfx_text[:50],
                font=meta_font,
                fill=(200, 100, 0)
            )


def _estimate_dialogue_height(
    dialogue: list,
    font: ImageFont.FreeTypeFont,
    width: int,
    draw: ImageDraw.Draw,
    config: dict
) -> int:
    """Estimate pixel height needed for dialogue section."""
    if not dialogue:
        return 0
    
    height = 20  # Header
    line_height = draw.textbbox((0, 0), "Ay", font=font)[3] + 2
    
    for d in dialogue[:3]:  # Estimate for first 3
        # Handle both dict and DialogueLine objects
        text = d.text if hasattr(d, 'text') else d.get("text", "")
        lines = wrap_text_to_width(text, font, width - 20, draw)
        height += line_height * (len(lines) + 1) + 4
    
    return height


def _render_dialogue_entry(
    draw: ImageDraw.Draw,
    dialogue,
    x: int,
    y: int,
    width: int,
    dialogue_font: ImageFont.FreeTypeFont,
    meta_font: ImageFont.FreeTypeFont,
    config: dict
) -> int:
    """Render single dialogue entry, return new y position."""
    # Handle both dict and DialogueLine objects
    character = dialogue.character if hasattr(dialogue, 'character') else dialogue.get("character", "???")
    text = dialogue.text if hasattr(dialogue, 'text') else dialogue.get("text", "")
    emotion = dialogue.emotion if hasattr(dialogue, 'emotion') else dialogue.get("emotion", "neutral")
    bubble_type = dialogue.bubble_type if hasattr(dialogue, 'bubble_type') else dialogue.get("bubble_type", "speech")
    
    # Bubble type indicator
    bubble_indicators = {
        "speech": "💬",
        "thought": "💭",
        "shout": "📢",
        "whisper": "🤫",
        "narration": "📖"
    }
    indicator = bubble_indicators.get(bubble_type, "💬")
    
    # Character name with emotion
    header = f"{indicator} {character} ({emotion}):"
    draw.text((x, y), header, font=meta_font, fill=config["character_color"])
    y += draw.textbbox((0, 0), header, font=meta_font)[3] + 2
    
    # Dialogue text (indented)
    indent = 15
    text_lines = wrap_text_to_width(f'"{text}"', dialogue_font, width - indent, draw)
    
    for line in text_lines[:3]:  # Max 3 lines per dialogue
        draw.text((x + indent, y), line, font=dialogue_font, fill=config["dialogue_color"])
        y += draw.textbbox((0, 0), line, font=dialogue_font)[3] + 2
    
    if len(text_lines) > 3:
        draw.text((x + indent, y), "...", font=dialogue_font, fill=config["dialogue_color"])
        y += 15
    
    return y + 4


# ============================================================================
# PAGE RENDERING
# ============================================================================

def render_storyboard_page(
    panels: list[Panel],
    layout,
    page_number: int,
    page_size: tuple[int, int] = None,
    config: dict = STORYBOARD_CONFIG
) -> Image.Image:
    """
    Render a complete storyboard page.
    
    Args:
        panels: List of panels for this page
        layout: Layout template to use
        page_number: Page number (for header)
        page_size: (width, height) in pixels
        config: Styling configuration
    
    Returns:
        PIL Image of storyboard page
    """
    if page_size is None:
        page_size = config["page_size"]
    
    # Create blank page
    image = Image.new("RGB", page_size, config["background_color"])
    draw = ImageDraw.Draw(image)
    
    # Draw page header (original size)
    header_font = get_font(16, bold=True)
    header_text = f"STORYBOARD - Page {page_number}"
    draw.text((20, 15), header_text, font=header_font, fill=(0, 0, 0))
    
    # Draw layout info (original size)
    meta_font = get_font(10)
    layout_text = f"Layout: {layout.name} | Panels: {len(panels)}"
    draw.text((20, 35), layout_text, font=meta_font, fill=(100, 100, 100))
    
    # Get panel positions from layout
    positions = layout.get_panel_positions(page_size)
    
    # Render each panel - ensure we render ALL panels provided
    panels_to_render = min(len(panels), len(positions))
    for i in range(panels_to_render):
        render_storyboard_panel(draw, panels[i], positions[i], config)
    
    # Warn if we couldn't fit all panels
    if len(panels) > len(positions):
        warning_font = get_font(12)
        warning_text = f"⚠ Warning: {len(panels) - len(positions)} panels didn't fit on page"
        draw.text((20, page_size[1] - 30), warning_text, font=warning_font, fill=(200, 0, 0))
    
    # Draw page border
    draw.rectangle(
        [10, 10, page_size[0] - 10, page_size[1] - 10],
        outline=(200, 200, 200),
        width=1
    )
    
    return image


# ============================================================================
# STORYBOARD GENERATION
# ============================================================================

def generate_storyboard(
    panels: list[Panel],
    layout_name: str,
    output_dir: str,
    page_size: tuple[int, int] = None,
    layout_selector: Callable = None
) -> list[dict]:
    """
    Generate complete storyboard from panels.
    
    Args:
        panels: All panels to include
        layout_name: Default layout name (or None if using selector)
        output_dir: Directory to save storyboard pages
        page_size: Page dimensions
        layout_selector: Optional function(panels, page_num, previous_layouts) -> layout_name
    
    Returns:
        List of dicts with page info: {"page_number", "layout", "panel_ids", "path"}
    """
    output_path = Path(output_dir) / "storyboard"
    output_path.mkdir(parents=True, exist_ok=True)
    
    storyboard_pages = []
    panel_index = 0
    page_number = 1
    previous_layouts = []  # Track layouts to prevent repetition
    
    while panel_index < len(panels):
        # Determine layout for this page
        if layout_selector:
            # Pass previous layouts to selector for variety control
            try:
                # Try new signature with previous_layouts parameter
                current_layout_name = layout_selector(panels[panel_index:], page_number, previous_layouts)
            except TypeError:
                # Fallback for old signature (backward compatibility)
                current_layout_name = layout_selector(panels[panel_index:], page_number)
        else:
            current_layout_name = layout_name or "grid_2x2"
        
        layout = get_layout(current_layout_name)
        
        # Get panels for this page
        page_panels = panels[panel_index:panel_index + layout.panel_count]
        
        # Render storyboard page
        image = render_storyboard_page(
            panels=page_panels,
            layout=layout,
            page_number=page_number,
            page_size=page_size
        )
        
        # Save with naming convention: storyboard_page_1.png
        filename = f"storyboard_page_{page_number}.png"
        filepath = output_path / filename
        image.save(filepath)
        
        # Record page info
        storyboard_pages.append({
            "page_number": page_number,
            "layout": current_layout_name,
            "panel_ids": [p.id for p in page_panels],
            "path": str(filepath)
        })
        
        # Track this layout for variety control
        previous_layouts.append(current_layout_name)
        
        panel_index += len(page_panels)
        page_number += 1
    
    return storyboard_pages


# ============================================================================
# STORYBOARD SUMMARY EXPORT
# ============================================================================

def export_storyboard_text(
    panels: list[Panel],
    output_dir: str
) -> str:
    """
    Export text-only storyboard summary for review.
    
    Returns path to text file.
    """
    output_path = Path(output_dir) / "storyboard" / "storyboard_summary.txt"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    lines = []
    lines.append("=" * 80)
    lines.append("STORYBOARD SUMMARY")
    lines.append("=" * 80)
    lines.append("")
    
    current_scene = None
    
    for panel in panels:
        # Scene header
        if panel.scene_id != current_scene:
            current_scene = panel.scene_id
            lines.append("")
            lines.append("-" * 60)
            lines.append(f"SCENE: {current_scene}")
            lines.append("-" * 60)
        
        lines.append("")
        lines.append(f"[{panel.id}] {panel.camera_angle.upper()}")
        lines.append(f"Characters: {', '.join(panel.characters)}")
        lines.append(f"Action: {panel.action}")
        lines.append(f"Description: {panel.description}")
        
        if panel.dialogue:
            lines.append("")
            lines.append("Dialogue:")
            for d in panel.dialogue:
                # Handle both dict and DialogueLine objects
                char = d.character if hasattr(d, 'character') else d.get("character", "???")
                text = d.text if hasattr(d, 'text') else d.get("text", "")
                btype = d.bubble_type if hasattr(d, 'bubble_type') else d.get("bubble_type", "speech")
                emotion = d.emotion if hasattr(d, 'emotion') else d.get("emotion", "neutral")
                lines.append(f"  [{btype}] {char} ({emotion}): \"{text}\"")
        
        if panel.sound_effects:
            sfx = ", ".join(
                s if isinstance(s, str) else s.text if hasattr(s, 'text') else s.get("text", "")
                for s in panel.sound_effects
            )
            lines.append(f"SFX: {sfx}")
    
    content = "\n".join(lines)
    output_path.write_text(content)
    
    return str(output_path)


# ============================================================================
# DYNAMIC LAYOUT SELECTION
# ============================================================================

def smart_layout_selector(remaining_panels: list[Panel], page_number: int, previous_layouts: list[str] = None) -> str:
    """
    Select layout based on upcoming panel content.
    
    This is an example layout selector function that can be passed to generate_storyboard.
    It analyzes panel characteristics to select appropriate layouts.
    
    RULE: No more than 2 consecutive pages with the same layout (adds variety)
    
    Args:
        remaining_panels: List of panels remaining to be laid out
        page_number: Current page number
        previous_layouts: List of previous layout names (used to prevent repetition)
    
    Returns:
        Layout name to use for this page
    """
    if not remaining_panels:
        return "grid_2x2"
    
    # Track previous layouts to prevent repetition
    if previous_layouts is None:
        previous_layouts = []
    
    # Check if we've had 2 of the same layout in a row
    force_different = False
    excluded_layout = None
    if len(previous_layouts) >= 2 and previous_layouts[-1] == previous_layouts[-2]:
        force_different = True
        excluded_layout = previous_layouts[-1]
    
    # Check first few panels for characteristics
    check_count = min(6, len(remaining_panels))
    panels_to_check = remaining_panels[:check_count]
    
    # Count dialogue-heavy panels
    dialogue_heavy = sum(1 for p in panels_to_check if len(p.dialogue) >= 3)
    
    # Check for dramatic moments
    has_dramatic = any(
        p.camera_angle in ["close-up", "extreme-wide"] or
        "reveal" in p.action.lower() or
        "shock" in p.action.lower()
        for p in panels_to_check
    )
    
    # Selection logic - build list of candidate layouts
    candidates = []
    
    if len(remaining_panels) == 1:
        candidates.append("single")
    elif has_dramatic and len(remaining_panels) >= 5:
        candidates.extend(["5_feature_bottom", "5_feature_top"])
    elif dialogue_heavy >= 3:
        candidates.append("grid_2x2")  # Fewer panels = more space for text
    elif len(remaining_panels) >= 6:
        candidates.extend(["grid_3x2", "6_dramatic"])
    elif len(remaining_panels) >= 4:
        candidates.extend(["grid_2x2", "4_grid"])
    else:
        candidates.append("cinematic")
    
    # If no candidates, use defaults
    if not candidates:
        candidates = ["grid_2x2", "cinematic", "dynamic"]
    
    # Filter out excluded layout if we need variety
    if force_different and excluded_layout:
        candidates = [c for c in candidates if c != excluded_layout]
        # If filtering removed all candidates, use a fallback
        if not candidates:
            fallback_options = ["grid_2x2", "grid_3x2", "cinematic", "dynamic", "5_feature_top"]
            candidates = [c for c in fallback_options if c != excluded_layout]
    
    # Return the first candidate (or a default)
    return candidates[0] if candidates else "grid_2x2"
