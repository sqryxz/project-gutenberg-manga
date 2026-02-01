#!/usr/bin/env python3
"""
Script to rerun the pipeline for Chapter 1 excluding character generation steps.
This script:
1. Loads existing state (with characters already generated)
2. Clears Chapter 1 scenes, panels, and pages
3. Runs scene breakdown for Chapter 1 only
4. Runs panel breakdown
5. Runs image generation
6. Runs page assembly
"""

from dotenv import load_dotenv
load_dotenv()  # Load .env before any other imports that need environment variables

import sys
from pathlib import Path
from pipeline import Pipeline
from core.logger import setup_logging
import logging

# Setup logging
setup_logging(verbose=True)

logger = logging.getLogger(__name__)

def rerun_chapter1_no_chars(state_path: str = "output/dorian-gray/state/dorian-gray_state.json", layout: str = None):
    """Rerun Chapter 1 pipeline excluding character generation steps."""
    
    state_file = Path(state_path)
    if not state_file.exists():
        logger.error(f"State file not found: {state_path}")
        sys.exit(1)
    
    # Extract book_id from state path
    # Format: output/{book_id}/state/{book_id}_state.json
    state_path_parts = state_file.parts
    if "state" in state_path_parts:
        state_index = state_path_parts.index("state")
        if state_index > 0:
            book_id = state_path_parts[state_index - 1]
        else:
            # Fallback: extract from filename
            book_id = state_file.stem.replace("_state", "")
    else:
        book_id = state_file.stem.replace("_state", "")
    
    project_output_dir = f"output/{book_id}"
    
    logger.info("="*60)
    logger.info("RERUNNING PIPELINE: CHAPTER 1 (EXCLUDING CHARACTER GENERATION)")
    logger.info("="*60)
    logger.info(f"State file: {state_path}")
    logger.info(f"Book ID: {book_id}")
    logger.info(f"Layout: {layout or 'grid_2x2 (default)'}")
    logger.info(f"Output directory: {project_output_dir}")
    logger.info("="*60)
    
    # Create pipeline with manga style
    config = {
        "style": "manga",
        "layout": layout or "grid_2x2",
        "non_interactive": True,  # Run without prompts
    }
    
    pipeline = Pipeline(config)
    
    try:
        # Load existing state
        logger.info("\n" + "="*60)
        logger.info("LOADING EXISTING STATE")
        logger.info("="*60)
        pipeline.resume(state_path)
        logger.info(f"✓ State loaded")
        logger.info(f"  Characters: {len(pipeline.state.characters)}")
        logger.info(f"  Existing scenes: {len(pipeline.state.scenes)}")
        logger.info(f"  Existing panels: {len(pipeline.state.panels)}")
        logger.info(f"  Existing pages: {len(pipeline.state.pages)}")
        
        # Clear Chapter 1 scenes, panels, and pages
        logger.info("\n" + "="*60)
        logger.info("CLEARING CHAPTER 1 DATA")
        logger.info("="*60)
        
        # Find Chapter 1 scene IDs
        chapter1_scene_ids = {s.id for s in pipeline.state.scenes 
                              if hasattr(s, 'chapter_id') and s.chapter_id == 'ch1'}
        
        initial_scene_count = len(pipeline.state.scenes)
        initial_panel_count = len(pipeline.state.panels)
        initial_page_count = len(pipeline.state.pages)
        
        # Remove Chapter 1 scenes
        pipeline.state.scenes = [s for s in pipeline.state.scenes 
                                 if not (hasattr(s, 'chapter_id') and s.chapter_id == 'ch1')]
        
        # Remove panels from Chapter 1 scenes
        pipeline.state.panels = [p for p in pipeline.state.panels 
                                 if not (hasattr(p, 'scene_id') and p.scene_id in chapter1_scene_ids)]
        
        # Clear all pages (they'll be regenerated)
        pipeline.state.pages = []
        
        # Save state after clearing
        pipeline.state.save(pipeline.state_path)
        
        logger.info(f"✓ Cleared {initial_scene_count - len(pipeline.state.scenes)} scenes")
        logger.info(f"✓ Cleared {initial_panel_count - len(pipeline.state.panels)} panels")
        logger.info(f"✓ Cleared {initial_page_count} pages")
        
        # Phase 1: Scene Breakdown (Chapter 1 only)
        logger.info("\n" + "="*60)
        logger.info("PHASE 1: SCENE BREAKDOWN (CHAPTER 1 ONLY)")
        logger.info("="*60)
        pipeline.run_scene_breakdown(chapter_range=(1, 1))
        logger.info(f"✓ Scene breakdown complete: Created {len(pipeline.state.scenes)} total scenes")
        
        # Phase 2: Panel Breakdown
        logger.info("\n" + "="*60)
        logger.info("PHASE 2: PANEL BREAKDOWN")
        logger.info("="*60)
        pipeline.run_panel_breakdown()
        logger.info(f"✓ Panel breakdown complete: Created {len(pipeline.state.panels)} total panels")
        
        # Phase 3: Image Generation (with dryrun)
        logger.info("\n" + "="*60)
        logger.info("PHASE 3: IMAGE GENERATION")
        logger.info("="*60)
        dryrun_results = pipeline.dryrun_image_generation()
        logger.info("IMAGE GENERATION DRYRUN")
        logger.info(f"Total panels: {dryrun_results['total_panels']}")
        logger.info(f"Panels with existing images: {dryrun_results['panels_with_images']}")
        logger.info(f"Panels to generate: {dryrun_results['panels_to_generate']}")
        logger.info(f"Image API calls required: {dryrun_results['image_api_calls']}")
        logger.info("="*60)
        
        # Clear existing images for Chapter 1 panels to force regeneration
        chapter1_scene_ids = {s.id for s in pipeline.state.scenes 
                              if hasattr(s, 'chapter_id') and s.chapter_id == 'ch1'}
        chapter1_panels = [p for p in pipeline.state.panels 
                           if hasattr(p, 'scene_id') and p.scene_id in chapter1_scene_ids]
        
        cleared_images = 0
        for panel in chapter1_panels:
            if panel.image_path:
                panel.image_path = None
                cleared_images += 1
        
        if cleared_images > 0:
            logger.info(f"Cleared {cleared_images} existing panel images to force regeneration")
            pipeline.state.save(pipeline.state_path)
        
        pipeline.run_panel_generation()
        logger.info("✓ Image generation complete")
        
        # Phase 4: Page Assembly
        logger.info("\n" + "="*60)
        logger.info("PHASE 4: PAGE ASSEMBLY")
        logger.info("="*60)
        pipeline.run_page_assembly(layout_name=config["layout"])
        logger.info(f"✓ Page assembly complete: Created {len(pipeline.state.pages)} pages")
        
        logger.info("\n" + "="*60)
        logger.info("PIPELINE COMPLETE!")
        logger.info("="*60)
        logger.info(f"Characters (existing): {len(pipeline.state.character_refs)}")
        logger.info(f"Scenes created: {len(pipeline.state.scenes)}")
        logger.info(f"Panels created: {len(pipeline.state.panels)}")
        logger.info(f"Pages created: {len(pipeline.state.pages)}")
        logger.info(f"Output directory: {project_output_dir}")
        logger.info("="*60)
        
    except Exception as e:
        logger.error(f"Pipeline failed: {e}", exc_info=True)
        raise

if __name__ == "__main__":
    state_path = sys.argv[1] if len(sys.argv) > 1 else "output/dorian-gray/state/dorian-gray_state.json"
    layout = sys.argv[2] if len(sys.argv) > 2 else None
    rerun_chapter1_no_chars(state_path, layout)
