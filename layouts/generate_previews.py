#!/usr/bin/env python3
"""Generate preview images for all layouts showing panel positions."""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from PIL import Image, ImageDraw, ImageFont
from layouts.templates import MANGA_LAYOUTS
from config.settings import DEFAULTS
from config.layouts import MARGIN_SIZE
from layouts import get_layout


def generate_layout_preview(layout_name: str, output_dir: Path) -> None:
    """Generate a preview image for a layout showing panel positions."""
    # Get layout
    layout = get_layout(layout_name)
    
    # Create page image
    page_size = DEFAULTS["page_size"]
    page_image = Image.new("RGB", page_size, "white")
    draw = ImageDraw.Draw(page_image)
    
    # Get panel positions (using same margin as actual rendering)
    positions = layout.get_panel_positions(page_size)
    
    # Draw each panel as a box
    for i, pos in enumerate(positions):
        # Draw rectangle outline
        x1, y1 = pos["x"], pos["y"]
        x2, y2 = x1 + pos["width"], y1 + pos["height"]
        
        # Draw panel box with border
        draw.rectangle(
            [(x1, y1), (x2, y2)],
            outline="black",
            width=3
        )
        
        # Add panel number label
        try:
            # Try to use a nice font
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 40)
        except:
            try:
                font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 40)
            except:
                font = ImageFont.load_default()
        
        # Calculate text position (center of panel)
        text = str(i + 1)
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        text_x = x1 + (pos["width"] - text_width) // 2
        text_y = y1 + (pos["height"] - text_height) // 2
        
        # Draw text with background for visibility
        padding = 10
        draw.rectangle(
            [(text_x - padding, text_y - padding), 
             (text_x + text_width + padding, text_y + text_height + padding)],
            fill="white",
            outline="black",
            width=2
        )
        draw.text((text_x, text_y), text, fill="black", font=font)
    
    # Add layout name and description at the top
    try:
        title_font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 60)
        desc_font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 36)
    except:
        try:
            title_font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 60)
            desc_font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 36)
        except:
            title_font = ImageFont.load_default()
            desc_font = ImageFont.load_default()
    
    template = MANGA_LAYOUTS[layout_name]
    title = f"{template.name} ({template.panel_count} panels)"
    description = template.description
    
    # Draw title background
    title_bbox = draw.textbbox((0, 0), title, font=title_font)
    title_height = title_bbox[3] - title_bbox[1]
    desc_bbox = draw.textbbox((0, 0), description, font=desc_font)
    desc_height = desc_bbox[3] - desc_bbox[1]
    
    header_height = title_height + desc_height + 40
    draw.rectangle(
        [(0, 0), (page_size[0], header_height)],
        fill="lightgray",
        outline="black",
        width=2
    )
    
    # Draw title and description
    draw.text((20, 10), title, fill="black", font=title_font)
    draw.text((20, title_height + 20), description, fill="black", font=desc_font)
    
    # Save image
    output_path = output_dir / f"{layout_name}_preview.png"
    page_image.save(output_path)
    print(f"✓ Generated preview: {output_path}")


def main():
    """Generate preview images for all layouts."""
    # Get layouts directory
    layouts_dir = Path(__file__).parent
    
    print(f"Generating layout previews in {layouts_dir}...")
    print(f"Found {len(MANGA_LAYOUTS)} layouts\n")
    
    # Generate preview for each layout
    for layout_name in sorted(MANGA_LAYOUTS.keys()):
        generate_layout_preview(layout_name, layouts_dir)
    
    print(f"\n✓ Generated {len(MANGA_LAYOUTS)} preview images")


if __name__ == "__main__":
    main()
