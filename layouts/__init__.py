from layouts.templates import get_layout_by_name, get_layout_for_panel_count, MANGA_LAYOUTS
from layouts.base import TemplateLayoutAdapter


def get_layout(name: str):
    """Factory function to get layout instance by name from MANGA_LAYOUTS templates."""
    if name in MANGA_LAYOUTS:
        template = get_layout_by_name(name)
        return TemplateLayoutAdapter(template)
    
    raise ValueError(f"Unknown layout: {name}. Available layouts: {list(MANGA_LAYOUTS.keys())}")
