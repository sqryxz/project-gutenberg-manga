import logging
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from models import Panel, Page
from layouts.base import BaseLayout
from modules.bubble_renderer import (
    get_bubble_style,
    draw_speech_bubble,
    draw_thought_bubble,
    draw_shout_bubble,
    calculate_bubble_positions,
    render_sound_effect,
    get_font,
    wrap_text,
    calculate_text_bbox,
    draw_text_in_bubble
)

logger = logging.getLogger(__name__)


def assemble_page(panels: list[Panel], layout_name: str, page_number: int) -> Page:
    """Assemble panels into a Page object.
    
    Args:
        panels: List of Panel objects
        layout_name: Name of the layout to use (string)
        page_number: Page number
    """
    panel_ids = [panel.id for panel in panels]
    
    page = Page(
        id=f"page_{page_number}",
        number=page_number,
        panel_ids=panel_ids,
        layout_name=layout_name,
        image_path=None
    )
    return page


def wrap_text(text: str, font, max_width: int, draw: ImageDraw.Draw) -> list[str]:
    """Wrap text to fit within max_width."""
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


def add_dialogue_bubbles(image: Image.Image, panel: Panel, position: dict) -> Image.Image:
    """Add dialogue bubbles to panel image with proper text wrapping and positioning.
    
    Supports different bubble types (speech, thought, shout, whisper, narration),
    emotion-based styling, and sound effects.
    """
    dialogue_lines = panel.get_dialogue_lines()
    if not dialogue_lines:
        return image
    
    # Store original mode for later conversion
    original_mode = image.mode
    
    # Convert image to RGBA for alpha compositing if needed
    if image.mode != "RGBA":
        image = image.convert("RGBA")
    
    draw = ImageDraw.Draw(image)
    
    # Calculate bubble positions (avoiding overlaps)
    bubble_positions = calculate_bubble_positions(panel, position)
    
    bubble_padding = 24  # 2x: 12 -> 24
    line_spacing = 8  # 2x: 4 -> 8
    max_bubble_width = min(position["width"] * 0.8, 800)  # 2x: Max 80% of panel width or 800px (was 70% and 400px)
    
    # Process each dialogue entry
    for i, dialogue in enumerate(dialogue_lines):
        bubble_type = dialogue.bubble_type or "speech"
        emotion = dialogue.emotion or "neutral"
        text = dialogue.text or ""
        character = dialogue.character or ""
        
        if not text:
            continue
        
        # Get bubble style based on type and emotion
        style = get_bubble_style(bubble_type, emotion)
        
        # Get font for this bubble
        font = get_font(style.font_size, style.font_style)
        
        # Get position for this bubble
        pos = bubble_positions[i] if i < len(bubble_positions) else bubble_positions[0] if bubble_positions else position
        
        # Wrap text to fit within bubble width
        wrapped_lines = wrap_text(text, font, int(pos.get("max_width", max_bubble_width) - 2 * bubble_padding), draw)
        
        # Calculate bubble bounding box
        bubble_bbox = calculate_text_bbox(wrapped_lines, font, pos, padding=bubble_padding, line_spacing=line_spacing)
        
        # Ensure bubble stays within panel bounds
        x1, y1, x2, y2 = bubble_bbox
        bubble_width = x2 - x1
        bubble_height = y2 - y1
        
        # Clamp to panel bounds (2x padding: 10 -> 20)
        edge_padding = 20
        x1 = max(position["x"] + edge_padding, min(x1, position["x"] + position["width"] - bubble_width - edge_padding))
        y1 = max(position["y"] + edge_padding, min(y1, position["y"] + position["height"] - bubble_height - edge_padding))
        x2 = x1 + bubble_width
        y2 = y1 + bubble_height
        
        # Create bubble image with RGBA for transparency
        bubble_width_int = int(bubble_width)
        bubble_height_int = int(bubble_height)
        bubble_img = Image.new("RGBA", (bubble_width_int, bubble_height_int), (255, 255, 255, 0))
        bubble_draw = ImageDraw.Draw(bubble_img)
        
        # Adjust bbox for bubble drawing (relative to bubble_img origin)
        relative_bbox = (0, 0, bubble_width_int, bubble_height_int)
        
        # Draw appropriate bubble shape based on type
        # Note: For tail positioning, we'd need character position detection (future enhancement)
        tail_target = None  # Could be enhanced to detect character position
        
        if bubble_type == "thought":
            draw_thought_bubble(bubble_draw, relative_bbox, style, tail_target)
        elif bubble_type == "shout":
            draw_shout_bubble(bubble_draw, relative_bbox, style, tail_target)
        elif bubble_type == "narration":
            # Narration boxes are rectangles (no rounded corners)
            bubble_draw.rectangle(
                relative_bbox,
                fill=style.fill_color,
                outline=style.outline_color,
                width=style.outline_width
            )
        else:
            # Standard speech bubble (and whisper)
            draw_speech_bubble(bubble_draw, relative_bbox, style, tail_target)
        
        # Draw text in bubble
        draw_text_in_bubble(bubble_draw, wrapped_lines, relative_bbox, font, style, 
                           padding=bubble_padding, line_spacing=line_spacing)
        
        # Paste bubble onto page image using alpha composite for proper transparency
        # Use the alpha channel as mask for proper transparency
        if bubble_img.mode == "RGBA":
            image.paste(bubble_img, (int(x1), int(y1)), bubble_img)
        else:
            image.paste(bubble_img, (int(x1), int(y1)))
    
    # Convert back to RGB before rendering sound effects (which expect RGB)
    if image.mode == "RGBA":
        # Create white background and composite
        bg = Image.new("RGB", image.size, (255, 255, 255))
        bg.paste(image, mask=image.split()[3])  # Use alpha channel as mask
        image = bg
    
    # Render sound effects
    sound_effects = panel.get_sound_effects()
    if sound_effects:
        for sfx in sound_effects:
            sfx_text = sfx.text if isinstance(sfx.text, str) else str(sfx.text)
            sfx_intensity = sfx.intensity or "medium"
            
            # Position sound effects in remaining space (top-right corner for now)
            # Could be enhanced to detect action areas
            sfx_pos = (
                int(position["x"] + position["width"] * 0.7),
                int(position["y"] + position["height"] * 0.1)
            )
            image = render_sound_effect(image, sfx_text, sfx_pos, sfx_intensity)
    
    # Ensure final image is RGB (page rendering expects RGB)
    if image.mode != "RGB":
        image = image.convert("RGB")
    
    return image


def render_page(page: Page, panels: list[Panel], layout: BaseLayout = None, page_size: tuple = None) -> Image.Image:
    """Render a page by compositing panel images.
    
    Args:
        page: Page object (contains layout_name)
        panels: List of Panel objects
        layout: Optional BaseLayout object. If not provided, uses page.layout_name to get layout.
        page_size: Optional page size tuple. If not provided, uses default from settings.
    """
    from layouts import get_layout
    from config.settings import DEFAULTS
    
    # Use page's layout_name if layout not provided
    if layout is None:
        layout = get_layout(page.layout_name)
    
    if page_size is None:
        page_size = DEFAULTS["page_size"]
    
    logger.debug(f"Rendering page {page.number} with {len(page.panel_ids)} panels, layout: {layout.name}")
    
    # Create blank page
    page_image = Image.new("RGB", page_size, "white")
    
    # Get panel positions from layout
    positions = layout.get_panel_positions(page_size)
    logger.debug(f"Layout provides {len(positions)} panel positions")
    
    # Load and paste each panel
    panels_rendered = 0
    for i, panel_id in enumerate(page.panel_ids):
        # Find panel object
        panel = next((p for p in panels if p.id == panel_id), None)
        if not panel:
            logger.warning(f"Panel {panel_id} not found in panels list for page {page.number}")
            continue
        if not panel.image_path:
            logger.warning(f"Panel {panel_id} has no image path, skipping")
            continue
        
        position = positions[i] if i < len(positions) else positions[0]
        
        # Load panel image
        try:
            panel_img = Image.open(panel.image_path)
            logger.debug(f"Loaded panel image: {panel.image_path}")
        except Exception as e:
            logger.warning(f"Could not load panel image {panel.image_path}: {e}")
            continue
        
        # Resize to fill the entire panel box (crop-to-fit to maintain aspect ratio)
        target_width = position["width"]
        target_height = position["height"]
        
        # Calculate scaling to cover the target area while maintaining aspect ratio
        img_ratio = panel_img.width / panel_img.height
        target_ratio = target_width / target_height
        
        if img_ratio > target_ratio:
            # Image is wider - fit to height and crop width
            new_height = target_height
            new_width = int(target_height * img_ratio)
            # Resize image
            panel_img = panel_img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            # Crop width to exact target size (center crop)
            left = (new_width - target_width) // 2
            panel_img = panel_img.crop((left, 0, left + target_width, target_height))
        else:
            # Image is taller - fit to width and crop height
            new_width = target_width
            new_height = int(target_width / img_ratio)
            # Resize image
            panel_img = panel_img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            # Crop height to exact target size (center crop)
            top = (new_height - target_height) // 2
            panel_img = panel_img.crop((0, top, target_width, top + target_height))
        
        logger.debug(f"Resized panel {panel_id} to {panel_img.width}x{panel_img.height} (target: {target_width}x{target_height})")
        
        # Paste panel at exact position (fills the box exactly)
        paste_x = position["x"]
        paste_y = position["y"]
        
        # Paste panel
        page_image.paste(panel_img, (paste_x, paste_y))
        panels_rendered += 1
        
        # Add dialogue bubbles
        if panel.dialogue:
            logger.debug(f"Adding {len(panel.dialogue)} dialogue bubbles to panel {panel_id}")
            page_image = add_dialogue_bubbles(page_image, panel, {
                "x": paste_x,
                "y": paste_y,
                "width": panel_img.width,
                "height": panel_img.height
            })
    
    logger.debug(f"Page {page.number} rendered with {panels_rendered}/{len(page.panel_ids)} panels")
    return page_image


def save_page(page: Page, image: Image.Image, output_base_dir: str = "output") -> str:
    """Save page image to file.
    
    Args:
        page: Page object
        image: PIL Image object
        output_base_dir: Base output directory (default: "output"). If project-specific, should be like "output/dorian-gray"
    """
    try:
        output_dir = Path(output_base_dir) / "pages"
        output_dir.mkdir(parents=True, exist_ok=True)
        logger.debug(f"Output directory ensured: {output_dir}")
        
        image_path = output_dir / f"page_{page.number}.png"
        image.save(image_path)
        logger.info(f"Page {page.number} saved: {image_path}")
        
        # Update page with image path
        page.image_path = str(image_path)
        
        return str(image_path)
    except Exception as e:
        error_msg = f"Failed to save page {page.number} to {image_path}: {e}"
        logger.error(error_msg)
        raise
