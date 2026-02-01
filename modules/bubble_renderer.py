"""Speech bubble rendering module with support for multiple bubble types, emotions, and sound effects."""

from dataclasses import dataclass
from typing import Optional, Literal, Tuple, List
from PIL import Image, ImageDraw, ImageFont
import math


@dataclass
class BubbleStyle:
    """Style configuration for a speech bubble."""
    fill_color: Tuple[int, int, int, int]
    outline_color: Tuple[int, int, int, int]
    outline_width: int
    corner_radius: int
    has_tail: bool
    tail_style: str  # "pointed", "curved", "cloud"
    font_size: int
    font_style: str  # "normal", "bold", "italic"


# Base bubble styles for different types
BUBBLE_STYLES = {
    "speech": BubbleStyle(
        fill_color=(255, 255, 255, 240),
        outline_color=(0, 0, 0, 255),
        outline_width=4,  # 2x: 2 -> 4
        corner_radius=40,  # 2x: 20 -> 40
        has_tail=True,
        tail_style="pointed",
        font_size=28,  # 2x: 14 -> 28
        font_style="normal"
    ),
    "thought": BubbleStyle(
        fill_color=(255, 255, 255, 220),
        outline_color=(100, 100, 100, 255),
        outline_width=4,  # 2x: 2 -> 4
        corner_radius=100,  # 2x: 50 -> 100 (Very rounded = cloud-like)
        has_tail=True,
        tail_style="cloud",  # Small circles leading to character
        font_size=26,  # 2x: 13 -> 26
        font_style="italic"
    ),
    "shout": BubbleStyle(
        fill_color=(255, 255, 200, 255),
        outline_color=(0, 0, 0, 255),
        outline_width=6,  # 2x: 3 -> 6
        corner_radius=0,  # Jagged edges handled separately
        has_tail=True,
        tail_style="pointed",
        font_size=36,  # 2x: 18 -> 36
        font_style="bold"
    ),
    "whisper": BubbleStyle(
        fill_color=(240, 240, 240, 200),
        outline_color=(150, 150, 150, 255),
        outline_width=2,  # 2x: 1 -> 2
        corner_radius=30,  # 2x: 15 -> 30
        has_tail=True,
        tail_style="pointed",
        font_size=22,  # 2x: 11 -> 22
        font_style="italic"
    ),
    "narration": BubbleStyle(
        fill_color=(255, 250, 220, 255),
        outline_color=(0, 0, 0, 255),
        outline_width=2,  # 2x: 1 -> 2
        corner_radius=0,  # Rectangle
        has_tail=False,
        tail_style="none",
        font_size=24,  # 2x: 12 -> 24
        font_style="normal"
    ),
}

# Emotion-based modifiers
EMOTION_MODIFIERS = {
    "angry": {"outline_color": (180, 0, 0, 255), "outline_width": 6},  # 2x: 3 -> 6
    "shocked": {"fill_color": (255, 255, 200, 255), "font_size": 32},  # 2x: 16 -> 32
    "sad": {"fill_color": (220, 230, 255, 240)},
    "happy": {"fill_color": (255, 255, 240, 255)},
    "scared": {"fill_color": (240, 240, 255, 230)},
    "worried": {"fill_color": (250, 250, 240, 240)},
    "excited": {"fill_color": (255, 250, 240, 255), "font_size": 32},  # 2x: 16 -> 32
}

# Sound effect styles
SOUND_EFFECT_STYLES = {
    "soft": {"font_size": 40, "color": (100, 100, 100, 255), "rotation": 0},  # 2x: 20 -> 40
    "medium": {"font_size": 64, "color": (50, 50, 50, 255), "rotation": -5},  # 2x: 32 -> 64
    "loud": {"font_size": 96, "color": (0, 0, 0, 255), "rotation": -10, "outline": True},  # 2x: 48 -> 96
    "muffled": {"font_size": 48, "color": (150, 150, 150, 255), "rotation": 0},  # 2x: 24 -> 48
}


def get_bubble_style(bubble_type: str, emotion: str = "neutral") -> BubbleStyle:
    """Get bubble style with emotion modifiers applied.
    
    Args:
        bubble_type: Type of bubble (speech, thought, shout, whisper, narration)
        emotion: Emotion modifier (neutral, happy, sad, angry, etc.)
    
    Returns:
        BubbleStyle with modifiers applied
    """
    base = BUBBLE_STYLES.get(bubble_type, BUBBLE_STYLES["speech"])
    modifiers = EMOTION_MODIFIERS.get(emotion, {})
    
    # Apply modifiers (only override specified fields)
    return BubbleStyle(
        fill_color=modifiers.get("fill_color", base.fill_color),
        outline_color=modifiers.get("outline_color", base.outline_color),
        outline_width=modifiers.get("outline_width", base.outline_width),
        corner_radius=base.corner_radius,
        has_tail=base.has_tail,
        tail_style=base.tail_style,
        font_size=modifiers.get("font_size", base.font_size),
        font_style=base.font_style
    )


def get_font(font_size: int, font_style: str = "normal") -> ImageFont.FreeTypeFont:
    """Get font with specified size and style.
    
    Args:
        font_size: Font size in pixels
        font_style: Font style (normal, bold, italic)
    
    Returns:
        PIL ImageFont object
    """
    # Try to load system fonts
    try:
        if font_style == "bold":
            font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", font_size)
        elif font_style == "italic":
            font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Italic.ttf", font_size)
        else:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", font_size)
    except:
        try:
            if font_style == "bold":
                font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", font_size)
            elif font_style == "italic":
                font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Italic.ttf", font_size)
            else:
                font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", font_size)
        except:
            # Fallback to default font
            try:
                font = ImageFont.load_default()
                # Scale default font if possible
                if hasattr(font, 'size'):
                    font.size = font_size
            except:
                font = ImageFont.load_default()
    
    return font


def generate_spiky_polygon(cx: float, cy: float, width: float, height: float, spikes: int = 12) -> List[Tuple[float, float]]:
    """Generate points for a spiky polygon (used for shout bubbles).
    
    Args:
        cx: Center x coordinate
        cy: Center y coordinate
        width: Width of the shape
        height: Height of the shape
        spikes: Number of spikes
    
    Returns:
        List of (x, y) tuples forming the polygon
    """
    points = []
    for i in range(spikes * 2):
        angle = (i * math.pi) / spikes
        if i % 2 == 0:
            # Outer point
            radius = max(width, height) / 2
        else:
            # Inner point (creates spike)
            radius = max(width, height) / 2 * 0.85
        
        x = cx + radius * math.cos(angle)
        y = cy + radius * math.sin(angle)
        points.append((x, y))
    
    return points


def draw_bubble_tail(draw: ImageDraw.Draw, bbox: Tuple[float, float, float, float], 
                     target: Tuple[float, float], style: BubbleStyle):
    """Draw tail pointing from bubble to target (character position).
    
    Args:
        draw: PIL ImageDraw object
        bbox: Bubble bounding box (x1, y1, x2, y2)
        target: Target position (x, y) to point tail at
        style: BubbleStyle with tail configuration
    """
    x1, y1, x2, y2 = bbox
    bx, by = (x1 + x2) / 2, y2  # Bottom center of bubble
    tx, ty = target
    
    # Adjust tail origin to be near the edge of the bubble
    # Find closest edge to target
    if abs(tx - x1) < abs(tx - x2):
        bx = x1 if abs(tx - x1) < abs(ty - y1) and abs(tx - x1) < abs(ty - y2) else (x1 + x2) / 2
    else:
        bx = x2 if abs(tx - x2) < abs(ty - y1) and abs(tx - x2) < abs(ty - y2) else (x1 + x2) / 2
    
    if abs(ty - y1) < abs(ty - y2):
        by = y1 if abs(ty - y1) < abs(tx - x1) and abs(ty - y1) < abs(tx - x2) else (y1 + y2) / 2
    else:
        by = y2 if abs(ty - y2) < abs(tx - x1) and abs(ty - y2) < abs(tx - x2) else (y1 + y2) / 2
    
    # Triangle tail for pointed style
    if style.tail_style == "pointed":
        tail_width = 30  # 2x: 15 -> 30
        points = [
            (bx - tail_width/2, by),
            (bx + tail_width/2, by),
            (tx, ty)
        ]
        draw.polygon(points, fill=style.fill_color, outline=style.outline_color, width=style.outline_width)
    elif style.tail_style == "cloud":
        # Thought bubble trail: small circles leading to character
        steps = 5
        for i in range(steps):
            t = (i + 1) / (steps + 1)
            x = bx + (tx - bx) * t
            y = by + (ty - by) * t
            radius = 16 - i * 2.4  # 2x: 8 -> 16, 1.2 -> 2.4
            if radius > 4:  # 2x: 2 -> 4
                draw.ellipse(
                    [x - radius, y - radius, x + radius, y + radius],
                    fill=style.fill_color,
                    outline=style.outline_color,
                    width=style.outline_width
                )


def draw_speech_bubble(draw: ImageDraw.Draw, bbox: Tuple[float, float, float, float], 
                       style: BubbleStyle, tail_target: Optional[Tuple[float, float]] = None):
    """Draw standard speech bubble with optional tail.
    
    Args:
        draw: PIL ImageDraw object
        bbox: Bubble bounding box (x1, y1, x2, y2)
        style: BubbleStyle configuration
        tail_target: Optional (x, y) position to point tail at
    """
    x1, y1, x2, y2 = bbox
    
    # Draw rounded rectangle
    try:
        draw.rounded_rectangle(
            [x1, y1, x2, y2],
            radius=style.corner_radius,
            fill=style.fill_color,
            outline=style.outline_color,
            width=style.outline_width
        )
    except (AttributeError, TypeError):
        # Fallback for older Pillow versions
        draw.rectangle(
            [x1, y1, x2, y2],
            fill=style.fill_color,
            outline=style.outline_color,
            width=style.outline_width
        )
    
    # Draw tail if needed
    if style.has_tail and tail_target:
        draw_bubble_tail(draw, bbox, tail_target, style)


def draw_thought_bubble(draw: ImageDraw.Draw, bbox: Tuple[float, float, float, float],
                        style: BubbleStyle, tail_target: Optional[Tuple[float, float]] = None):
    """Draw cloud-like thought bubble.
    
    Args:
        draw: PIL ImageDraw object
        bbox: Bubble bounding box (x1, y1, x2, y2)
        style: BubbleStyle configuration
        tail_target: Optional (x, y) position to point tail at
    """
    x1, y1, x2, y2 = bbox
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    width, height = x2 - x1, y2 - y1
    
    # Draw main ellipse
    draw.ellipse([x1, y1, x2, y2], fill=style.fill_color, outline=style.outline_color, width=style.outline_width)
    
    # Draw cloud bumps around edge (scalloped effect)
    bump_size = min(width, height) * 0.1
    num_bumps = 8
    for i in range(num_bumps):
        angle = (i * 2 * math.pi) / num_bumps
        bump_x = cx + (width / 2 - bump_size / 2) * math.cos(angle)
        bump_y = cy + (height / 2 - bump_size / 2) * math.sin(angle)
        draw.ellipse(
            [bump_x - bump_size/2, bump_y - bump_size/2, bump_x + bump_size/2, bump_y + bump_size/2],
            fill=style.fill_color,
            outline=style.outline_color,
            width=style.outline_width
        )
    
    # Draw thought trail (small circles leading to character)
    if tail_target:
        draw_bubble_tail(draw, bbox, tail_target, style)


def draw_shout_bubble(draw: ImageDraw.Draw, bbox: Tuple[float, float, float, float],
                      style: BubbleStyle, tail_target: Optional[Tuple[float, float]] = None):
    """Draw jagged/spiky shout bubble.
    
    Args:
        draw: PIL ImageDraw object
        bbox: Bubble bounding box (x1, y1, x2, y2)
        style: BubbleStyle configuration
        tail_target: Optional (x, y) position to point tail at
    """
    x1, y1, x2, y2 = bbox
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    width, height = x2 - x1, y2 - y1
    
    # Generate spiky polygon points
    points = generate_spiky_polygon(cx, cy, width, height, spikes=12)
    
    draw.polygon(points, fill=style.fill_color, outline=style.outline_color, width=style.outline_width)
    
    # Draw tail if needed
    if style.has_tail and tail_target:
        draw_bubble_tail(draw, bbox, tail_target, style)


def draw_text_in_bubble(draw: ImageDraw.Draw, wrapped_text: List[str], bbox: Tuple[float, float, float, float],
                        font: ImageFont.FreeTypeFont, style: BubbleStyle, padding: int = 24, line_spacing: int = 8):
    """Draw text within bubble, centered.
    
    Args:
        draw: PIL ImageDraw object
        wrapped_text: List of text lines
        bbox: Bubble bounding box (x1, y1, x2, y2)
        font: Font to use
        style: BubbleStyle (for text color)
        padding: Internal padding
        line_spacing: Space between lines
    """
    x1, y1, x2, y2 = bbox
    
    # Calculate total text height
    temp_img = Image.new("RGB", (100, 100), "white")
    temp_draw = ImageDraw.Draw(temp_img)
    line_heights = []
    line_widths = []
    for line in wrapped_text:
        bbox_text = temp_draw.textbbox((0, 0), line, font=font)
        line_heights.append(bbox_text[3] - bbox_text[1])
        line_widths.append(bbox_text[2] - bbox_text[0])
    
    total_text_height = sum(line_heights) + (len(wrapped_text) - 1) * line_spacing
    
    # Center text vertically
    start_y = y1 + (y2 - y1 - total_text_height) / 2
    
    # Draw each line, centered horizontally
    current_y = start_y
    for i, line in enumerate(wrapped_text):
        bbox_text = temp_draw.textbbox((0, 0), line, font=font)
        line_width = bbox_text[2] - bbox_text[0]
        text_x = x1 + (x2 - x1 - line_width) / 2
        
        draw.text(
            (text_x, current_y),
            line,
            fill=(0, 0, 0, 255),  # Black text
            font=font
        )
        current_y += line_heights[i] + line_spacing


def wrap_text(text: str, font: ImageFont.FreeTypeFont, max_width: int, draw: ImageDraw.Draw) -> List[str]:
    """Wrap text to fit within max_width.
    
    Args:
        text: Text to wrap
        font: Font to use for measurement
        max_width: Maximum width in pixels
        draw: ImageDraw object for text measurement
    
    Returns:
        List of wrapped lines
    """
    words = text.split()
    lines = []
    current_line = []
    
    for word in words:
        test_line = " ".join(current_line + [word])
        bbox = draw.textbbox((0, 0), test_line, font=font)
        test_width = bbox[2] - bbox[0]
        
        if test_width <= max_width:
            current_line.append(word)
        else:
            if current_line:
                lines.append(" ".join(current_line))
            current_line = [word]
    
    if current_line:
        lines.append(" ".join(current_line))
    
    return lines if lines else [text]


def calculate_text_bbox(wrapped_text: List[str], font: ImageFont.FreeTypeFont, 
                        position: dict, padding: int = 24, line_spacing: int = 8) -> Tuple[float, float, float, float]:
    """Calculate bounding box for text with padding.
    
    Args:
        wrapped_text: List of text lines
        font: Font to use
        position: Position dict with x, y, max_width, max_height
        padding: Internal padding
        line_spacing: Space between lines
    
    Returns:
        Bounding box tuple (x1, y1, x2, y2)
    """
    # Create temporary image for measurement
    temp_img = Image.new("RGB", (1000, 1000), "white")
    temp_draw = ImageDraw.Draw(temp_img)
    
    line_heights = []
    line_widths = []
    for line in wrapped_text:
        bbox = temp_draw.textbbox((0, 0), line, font=font)
        line_heights.append(bbox[3] - bbox[1])
        line_widths.append(bbox[2] - bbox[0])
    
    total_text_height = sum(line_heights) + (len(wrapped_text) - 1) * line_spacing
    max_text_width = max(line_widths) if line_widths else 0
    
    # Calculate bubble dimensions
    bubble_width = max_text_width + 2 * padding
    bubble_height = total_text_height + 2 * padding
    
    # Ensure minimum size (2x larger)
    bubble_width = max(bubble_width, 200)  # 2x: 100 -> 200
    bubble_height = max(bubble_height, 80)  # 2x: 40 -> 80
    
    # Center in available space or use position hint
    bubble_x = position["x"] + (position.get("max_width", 800) - bubble_width) / 2  # 2x: 400 -> 800
    bubble_y = position["y"]
    
    # Ensure within bounds
    if "max_width" in position:
        bubble_x = max(position["x"], min(bubble_x, position["x"] + position["max_width"] - bubble_width))
    if "max_height" in position:
        bubble_y = max(position["y"], min(bubble_y, position["y"] + position["max_height"] - bubble_height))
    
    return (bubble_x, bubble_y, bubble_x + bubble_width, bubble_y + bubble_height)


def place_in_reading_order(bounds: dict, index: int, total: int, used: List[dict]) -> dict:
    """Place bubbles in manga reading order (left-to-right, top-to-bottom for western comics).
    
    Args:
        bounds: Panel bounds dict with x, y, width, height
        index: Current bubble index
        total: Total number of bubbles
        used: List of already-used regions
    
    Returns:
        Position dict with x, y, max_width, max_height
    """
    # Divide panel into grid based on dialogue count
    cols = min(2, total)
    rows = (total + 1) // 2
    
    row = index // cols
    col = index % cols
    
    # Calculate position (with padding from edges)
    padding = 20  # 2x: 10 -> 20
    cell_width = (bounds["width"] - 2 * padding) / cols
    cell_height = (bounds["height"] - 2 * padding) / rows
    
    x = bounds["x"] + padding + col * cell_width
    y = bounds["y"] + padding + row * cell_height
    
    return {"x": x, "y": y, "max_width": cell_width - 20, "max_height": cell_height - 20}  # 2x: 10 -> 20


def calculate_bubble_positions(panel, panel_bounds: dict, character_positions: dict = None) -> List[dict]:
    """Calculate optimal bubble positions avoiding overlaps.
    
    Args:
        panel: Panel object with dialogue
        panel_bounds: Panel bounds dict with x, y, width, height
        character_positions: Optional dict of character_name -> (x, y) in panel
    
    Returns:
        List of position dicts for each dialogue entry
    """
    positions = []
    used_regions = []
    
    dialogue_lines = panel.get_dialogue_lines()
    
    for i, dialogue in enumerate(dialogue_lines):
        bubble_type = dialogue.bubble_type
        character = dialogue.character
        
        # Narration boxes go at top or bottom edges
        if bubble_type == "narration":
            if i == 0:
                # First narration goes at top
                pos = {
                    "x": panel_bounds["x"] + 20,  # 2x: 10 -> 20
                    "y": panel_bounds["y"] + 20,  # 2x: 10 -> 20
                    "max_width": panel_bounds["width"] - 40,  # 2x: 20 -> 40
                    "max_height": min(panel_bounds["height"] * 0.2, 200)  # 2x: 100 -> 200
                }
            else:
                # Later narration goes at bottom
                pos = {
                    "x": panel_bounds["x"] + 20,  # 2x: 10 -> 20
                    "y": panel_bounds["y"] + panel_bounds["height"] - 200,  # 2x: 100 -> 200
                    "max_width": panel_bounds["width"] - 40,  # 2x: 20 -> 40
                    "max_height": 200  # 2x: 100 -> 200
                }
        else:
            # Speech/thought bubbles positioned in reading order
            # For now, use simple reading order (can be enhanced with character detection)
            pos = place_in_reading_order(panel_bounds, i, len(dialogue_lines), used_regions)
        
        positions.append(pos)
        used_regions.append(pos)
    
    return positions


def render_sound_effect(image: Image.Image, text: str, position: Tuple[int, int], 
                        intensity: str = "medium") -> Image.Image:
    """Render manga-style sound effect text.
    
    Args:
        image: PIL Image to render on
        text: Sound effect text
        position: (x, y) position
        intensity: Intensity level (soft, medium, loud, muffled)
    
    Returns:
        Modified PIL Image with sound effect rendered
    """
    style = SOUND_EFFECT_STYLES.get(intensity, SOUND_EFFECT_STYLES["medium"])
    
    # Create text layer for rotation
    txt_layer = Image.new("RGBA", image.size, (255, 255, 255, 0))
    draw = ImageDraw.Draw(txt_layer)
    
    font = get_font(style["font_size"], "bold")
    
    # Draw outline if loud
    if style.get("outline"):
        # Draw text multiple times offset for outline effect
        for dx, dy in [(-2, -2), (-2, 2), (2, -2), (2, 2), (-2, 0), (2, 0), (0, -2), (0, 2)]:
            draw.text((position[0] + dx, position[1] + dy), text, font=font, fill=(255, 255, 255, 255))
    
    draw.text(position, text, font=font, fill=style["color"])
    
    # Rotate if specified
    if style.get("rotation"):
        # Calculate bounding box
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        # Create rotated text
        rotated = txt_layer.rotate(style["rotation"], center=position, resample=Image.Resampling.BICUBIC, expand=False)
        # Composite back onto original
        image = Image.alpha_composite(image.convert("RGBA"), rotated).convert("RGB")
    else:
        # Composite without rotation
        image = Image.alpha_composite(image.convert("RGBA"), txt_layer).convert("RGB")
    
    return image
