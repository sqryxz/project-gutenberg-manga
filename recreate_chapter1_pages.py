#!/usr/bin/env python3
"""
Script to recreate pages for chapter 1.
This script loads the state, filters to only chapter 1 panels, and runs page assembly.
"""

import sys
from pathlib import Path
from pipeline import Pipeline
from core.state import PipelineState
from config.settings import DEFAULTS

def recreate_chapter1_pages(state_path: str, layout: str = None, use_dynamic: bool = False):
    """Recreate pages for chapter 1 only.
    
    Args:
        state_path: Path to state JSON file
        layout: Layout name to use (e.g., "grid_2x2", "cinematic", "5_feature_top")
                Use "dynamic" for content-aware layout selection
        use_dynamic: If True, use dynamic content-aware layout selection (overrides layout parameter)
    """
    
    # Load state
    print(f"Loading state from {state_path}...")
    state = PipelineState.load(state_path)
    
    # Extract project output directory from state path
    state_path_obj = Path(state_path)
    if "state" in state_path_obj.parts:
        state_index = state_path_obj.parts.index("state")
        if state_index > 0:
            project_output_dir = "/".join(state_path_obj.parts[:state_index])
        else:
            # Legacy format
            book_id = state_path_obj.stem.replace("_state", "")
            project_output_dir = f"output/{book_id}"
    else:
        project_output_dir = str(state_path_obj.parent.parent)
    
    print(f"Project output directory: {project_output_dir}")
    
    # Filter panels to only chapter 1
    print("\nFiltering panels to chapter 1 only...")
    original_panel_count = len(state.panels)
    
    # Filter panels where ID starts with "ch1_"
    chapter1_panels = []
    panels_with_images = 0
    for panel in state.panels:
        # Handle both Pydantic models and dicts
        panel_id = panel.id if hasattr(panel, 'id') else panel.get('id', '')
        if panel_id.startswith('ch1_'):
            chapter1_panels.append(panel)
            # Count panels with images
            image_path = panel.image_path if hasattr(panel, 'image_path') else panel.get('image_path')
            if image_path:
                panels_with_images += 1
    
    state.panels = chapter1_panels
    print(f"Filtered panels: {original_panel_count} -> {len(chapter1_panels)}")
    print(f"Chapter 1 panels with images: {panels_with_images}")
    
    # Filter scenes to only chapter 1 (for reference)
    print("\nFiltering scenes to chapter 1 only...")
    original_scene_count = len(state.scenes)
    chapter1_scenes = []
    for scene in state.scenes:
        scene_id = scene.id if hasattr(scene, 'id') else scene.get('id', '')
        chapter_id = scene.chapter_id if hasattr(scene, 'chapter_id') else scene.get('chapter_id', '')
        if scene_id.startswith('ch1_') or chapter_id == 'ch1':
            chapter1_scenes.append(scene)
    
    state.scenes = chapter1_scenes
    print(f"Filtered scenes: {original_scene_count} -> {len(chapter1_scenes)}")
    
    # Clear existing pages (we'll recreate them)
    print("\nClearing existing pages...")
    original_page_count = len(state.pages)
    state.pages = []
    print(f"Cleared {original_page_count} pages")
    
    # Update state stage to "images" so we can run page assembly
    state.current_stage = "images"
    state.current_index = len([p for p in state.panels if p.image_path])
    
    # Save filtered state
    state.save(state_path)
    print(f"\nFiltered state saved to {state_path}")
    
    # Create pipeline and run page assembly
    print("\n" + "="*60)
    print("RECREATING CHAPTER 1 PAGES")
    print("="*60)
    
    # Determine layout mode
    if use_dynamic or layout == "dynamic":
        print("Using dynamic content-aware layout selection")
        layout_name = None
        layout_per_page = "dynamic"
    else:
        layout_name = layout or DEFAULTS["layout"]
        layout_per_page = None
        print(f"Using layout: {layout_name}")
    
    config = {
        "layout": layout_name or DEFAULTS["layout"],  # Fallback for config
        "non_interactive": True,  # Run without prompts
    }
    
    pipeline = Pipeline(config)
    pipeline.state = state
    pipeline.state_path = state_path
    pipeline.project_output_dir = project_output_dir
    
    # Run page assembly
    if use_dynamic or layout == "dynamic":
        pipeline.run_page_assembly(dynamic_layout=True)
    else:
        pipeline.run_page_assembly(layout_name=layout_name)
    
    print("\n" + "="*60)
    print("CHAPTER 1 PAGES RECREATED SUCCESSFULLY")
    print("="*60)
    print(f"Created {len(pipeline.state.pages)} pages")
    print(f"Pages saved to: {project_output_dir}/pages/")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 recreate_chapter1_pages.py <state_path> [layout]")
        print("")
        print("Examples:")
        print("  # Use dynamic content-aware layout selection")
        print("  python3 recreate_chapter1_pages.py output/dorian-gray/state/dorian-gray_state.json dynamic")
        print("")
        print("  # Use a specific layout")
        print("  python3 recreate_chapter1_pages.py output/dorian-gray/state/dorian-gray_state.json grid_2x2")
        print("")
        print("  # Use default layout")
        print("  python3 recreate_chapter1_pages.py output/dorian-gray/state/dorian-gray_state.json")
        print("")
        print("Available layouts: grid_2x2, grid_3x2, cinematic, single, 5_feature_top,")
        print("                   5_feature_bottom, 6_dramatic, 4_grid, 3_vertical, 2_split")
        sys.exit(1)
    
    state_path = sys.argv[1]
    layout = sys.argv[2] if len(sys.argv) > 2 else None
    
    if not Path(state_path).exists():
        print(f"Error: State file not found: {state_path}")
        sys.exit(1)
    
    # Check if dynamic layout is requested
    use_dynamic = layout == "dynamic"
    
    recreate_chapter1_pages(state_path, layout, use_dynamic=use_dynamic)
