"""Content-aware layout selection module for choosing optimal layouts based on panel content."""

from typing import List, Optional
from models import Panel, Scene
from layouts.templates import MANGA_LAYOUTS


def select_layout(panels: List[Panel], scenes: Optional[List[Scene]] = None) -> str:
    """Select optimal layout based on panel content and characteristics.
    
    Uses content-aware heuristics to choose the best layout:
    - Panel count
    - Dialogue density
    - Camera angles (dramatic moments)
    - Action vs. dialogue balance
    
    Args:
        panels: List of Panel objects for a page
        scenes: Optional list of Scene objects (for scene context)
    
    Returns:
        Layout name (string) from MANGA_LAYOUTS
    """
    panel_count = len(panels)
    
    if panel_count == 0:
        return "single"  # Fallback
    elif panel_count == 1:
        return "single"
    
    # Calculate dialogue density
    total_dialogue = sum(len(panel.get_dialogue_lines()) for panel in panels)
    dialogue_heavy = total_dialogue > panel_count * 2
    
    # Check for dramatic moments (climax/reveal indicators)
    # Look for extreme camera angles combined with reveal/reaction actions
    has_climax = False
    for panel in panels:
        is_extreme = panel.camera_angle in ["extreme-wide", "close-up", "bird-eye", "worm-eye"]
        action_lower = (panel.action or "").lower()
        has_reveal = any(word in action_lower for word in ["reveal", "climax", "discover", "realize", "shock", "surprise"])
        
        if is_extreme and has_reveal:
            has_climax = True
            break
    
    # Check if last panel is dramatic (good for feature_bottom layout)
    last_panel_dramatic = False
    if panels:
        last = panels[-1]
        last_panel_dramatic = (
            last.camera_angle in ["extreme-wide", "close-up"] and
            any(word in (last.action or "").lower() for word in ["reveal", "climax", "ending", "conclusion"])
        )
    
    # Selection logic based on panel count and content characteristics
    if panel_count == 2:
        # Two panels: use split layout
        return "2_split"
    
    elif panel_count == 3:
        # Three panels: cinematic for establishing shots, vertical for dialogue
        if not dialogue_heavy:
            return "cinematic"  # Good for establishing shots
        else:
            return "3_vertical"  # Better for dialogue-heavy sequences
    
    elif panel_count == 4:
        # Four panels: standard grid
        return "grid_2x2"
    
    elif panel_count == 5:
        # Five panels: feature layouts based on dramatic moment position
        if last_panel_dramatic or has_climax:
            return "5_feature_bottom"  # Big panel at bottom for reveal/climax
        else:
            return "5_feature_top"  # Big panel at top for establishing
    
    elif panel_count == 6:
        # Six panels: dramatic layout if has climax, otherwise dense grid
        if has_climax:
            return "6_dramatic"
        else:
            return "grid_3x2"  # Dense action grid
    
    elif panel_count >= 7:
        # Many panels: use dense grid (will need to handle overflow)
        return "grid_3x2"
    
    # Fallback
    return "grid_2x2"


def select_layout_for_panels(panels: List[Panel], scenes: Optional[List[Scene]] = None, 
                              scene_map: Optional[dict] = None) -> str:
    """Select layout for a list of panels with optional scene context.
    
    This is a convenience function that can look up scene information if provided.
    
    Args:
        panels: List of Panel objects
        scenes: Optional list of all Scene objects
        scene_map: Optional dict mapping scene_id -> Scene (for faster lookup)
    
    Returns:
        Layout name (string)
    """
    # If scene_map provided, use it; otherwise build from scenes list
    if scene_map is None and scenes:
        scene_map = {scene.id: scene for scene in scenes}
    
    # Get relevant scenes for these panels
    relevant_scenes = []
    if scene_map:
        seen_scene_ids = set()
        for panel in panels:
            if panel.scene_id and panel.scene_id not in seen_scene_ids:
                if panel.scene_id in scene_map:
                    relevant_scenes.append(scene_map[panel.scene_id])
                    seen_scene_ids.add(panel.scene_id)
    
    return select_layout(panels, relevant_scenes if relevant_scenes else None)


def get_layout_for_page(panels: List[Panel], page_number: int = None, 
                        scenes: Optional[List[Scene]] = None,
                        previous_layouts: Optional[List[str]] = None) -> str:
    """Get layout for a page based on its panels.
    
    This is the main entry point for dynamic layout selection during page assembly.
    Enforces variety rule: no more than 2 consecutive pages with the same layout.
    
    Args:
        panels: List of Panel objects for the page
        page_number: Optional page number (currently unused, for future enhancements)
        scenes: Optional list of Scene objects for context
        previous_layouts: Optional list of previous layout names (for variety control)
    
    Returns:
        Layout name (string) from MANGA_LAYOUTS
    """
    # Get the content-based layout selection
    selected_layout = select_layout_for_panels(panels, scenes)
    
    # Apply variety rule: no more than 2 consecutive pages with same layout
    if previous_layouts and len(previous_layouts) >= 2:
        if previous_layouts[-1] == previous_layouts[-2] == selected_layout:
            # We'd have 3 in a row, need to pick an alternative
            panel_count = len(panels)
            
            # Build alternative candidates based on panel count
            alternatives = []
            if panel_count == 2:
                alternatives = ["2_split", "cinematic"]
            elif panel_count == 3:
                alternatives = ["cinematic", "3_vertical"]
            elif panel_count == 4:
                alternatives = ["grid_2x2", "4_grid"]
            elif panel_count == 5:
                alternatives = ["5_feature_top", "5_feature_bottom", "dynamic"]
            elif panel_count == 6:
                alternatives = ["grid_3x2", "6_dramatic"]
            else:
                alternatives = ["grid_3x2", "grid_2x2", "dynamic"]
            
            # Remove the selected layout from alternatives
            alternatives = [a for a in alternatives if a != selected_layout]
            
            if alternatives:
                return alternatives[0]
    
    return selected_layout
