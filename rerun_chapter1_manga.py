#!/usr/bin/env python3
"""
Script to rerun the entire pipeline for character generation and Chapter 1 in manga style.
This script:
1. Runs character generation (ingestion, character extraction, character sheets) with manga style
2. Runs scene breakdown for Chapter 1 only
3. Runs panel breakdown
4. Runs image generation
5. Runs page assembly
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

def rerun_chapter1_manga(input_file: str = "dorian-gray.txt"):
    """Rerun character generation and Chapter 1 in manga style."""
    
    input_path = Path(input_file)
    if not input_path.exists():
        logger.error(f"Input file not found: {input_file}")
        sys.exit(1)
    
    # Determine book ID and output paths
    book_id = input_path.stem.lower().replace(' ', '_')
    project_output_dir = f"output/{book_id}"
    state_path = f"{project_output_dir}/state/{book_id}_state.json"
    
    logger.info("="*60)
    logger.info("RERUNNING PIPELINE: CHARACTER GENERATION + CHAPTER 1 (MANGA STYLE)")
    logger.info("="*60)
    logger.info(f"Input file: {input_file}")
    logger.info(f"Style: manga")
    logger.info(f"Chapters: 1 only")
    logger.info(f"Output directory: {project_output_dir}")
    logger.info("="*60)
    
    # Create pipeline with manga style
    config = {
        "style": "manga",
        "layout": "grid_2x2",  # Default layout
        "non_interactive": True,  # Run without prompts
    }
    
    pipeline = Pipeline(config)
    pipeline.project_output_dir = project_output_dir
    pipeline.state_path = state_path
    
    try:
        # Phase 1: Ingestion
        logger.info("\n" + "="*60)
        logger.info("PHASE 1: INGESTION")
        logger.info("="*60)
        pipeline.run_ingestion(str(input_path))
        logger.info("✓ Ingestion complete")
        
        # Phase 2: Character Extraction
        logger.info("\n" + "="*60)
        logger.info("PHASE 2: CHARACTER EXTRACTION")
        logger.info("="*60)
        pipeline.run_character_extraction()
        logger.info(f"✓ Character extraction complete: Found {len(pipeline.state.characters)} characters")
        
        # Phase 3: Character Sheets (with manga style)
        logger.info("\n" + "="*60)
        logger.info("PHASE 3: CHARACTER SHEETS (MANGA STYLE)")
        logger.info("="*60)
        pipeline.run_character_sheets()
        logger.info(f"✓ Character sheets complete: Generated {len(pipeline.state.character_refs)} reference images")
        
        # Phase 4: Scene Breakdown (Chapter 1 only)
        logger.info("\n" + "="*60)
        logger.info("PHASE 4: SCENE BREAKDOWN (CHAPTER 1 ONLY)")
        logger.info("="*60)
        # Clear existing scenes for Chapter 1 to force regeneration
        pipeline.state.scenes = [s for s in pipeline.state.scenes if not (hasattr(s, 'chapter_id') and s.chapter_id == 'ch1')]
        pipeline.run_scene_breakdown(chapter_range=(1, 1))
        logger.info(f"✓ Scene breakdown complete: Created {len(pipeline.state.scenes)} scenes")
        
        # Phase 5: Panel Breakdown
        logger.info("\n" + "="*60)
        logger.info("PHASE 5: PANEL BREAKDOWN")
        logger.info("="*60)
        # Clear existing panels for Chapter 1 to force regeneration
        chapter1_scene_ids = {s.id for s in pipeline.state.scenes if hasattr(s, 'chapter_id') and s.chapter_id == 'ch1'}
        pipeline.state.panels = [p for p in pipeline.state.panels if not (hasattr(p, 'scene_id') and p.scene_id in chapter1_scene_ids)]
        pipeline.run_panel_breakdown()
        logger.info(f"✓ Panel breakdown complete: Created {len(pipeline.state.panels)} panels")
        
        # Phase 6: Image Generation (with dryrun)
        logger.info("\n" + "="*60)
        logger.info("PHASE 6: IMAGE GENERATION (MANGA STYLE)")
        logger.info("="*60)
        dryrun_results = pipeline.dryrun_image_generation()
        logger.info("IMAGE GENERATION DRYRUN")
        logger.info(f"Total panels: {dryrun_results['total_panels']}")
        logger.info(f"Panels with existing images: {dryrun_results['panels_with_images']}")
        logger.info(f"Panels to generate: {dryrun_results['panels_to_generate']}")
        logger.info(f"Image API calls required: {dryrun_results['image_api_calls']}")
        logger.info("="*60)
        
        # Clear existing images for Chapter 1 panels to force regeneration
        chapter1_panels = [p for p in pipeline.state.panels if hasattr(p, 'scene_id') and p.scene_id in chapter1_scene_ids]
        for panel in chapter1_panels:
            panel.image_path = None
        
        pipeline.run_panel_generation()
        logger.info("✓ Image generation complete")
        
        # Phase 7: Page Assembly
        logger.info("\n" + "="*60)
        logger.info("PHASE 7: PAGE ASSEMBLY")
        logger.info("="*60)
        # Clear existing pages to force regeneration
        pipeline.state.pages = []
        pipeline.run_page_assembly(layout_name=config["layout"])
        logger.info(f"✓ Page assembly complete: Created {len(pipeline.state.pages)} pages")
        
        logger.info("\n" + "="*60)
        logger.info("PIPELINE COMPLETE!")
        logger.info("="*60)
        logger.info(f"Characters generated: {len(pipeline.state.character_refs)}")
        logger.info(f"Scenes created: {len(pipeline.state.scenes)}")
        logger.info(f"Panels created: {len(pipeline.state.panels)}")
        logger.info(f"Pages created: {len(pipeline.state.pages)}")
        logger.info(f"Output directory: {project_output_dir}")
        logger.info("="*60)
        
    except Exception as e:
        logger.error(f"Pipeline failed: {e}", exc_info=True)
        raise

if __name__ == "__main__":
    input_file = sys.argv[1] if len(sys.argv) > 1 else "dorian-gray.txt"
    rerun_chapter1_manga(input_file)
