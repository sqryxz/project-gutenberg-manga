import logging
import os
from pathlib import Path
from models import Book
from core.state import PipelineState
from core.openrouter_client import OpenRouterClient
from config.settings import OPENROUTER_API_KEY, MODELS, DEFAULTS
from modules.ingestion import ingest
from modules.character_ref import extract_characters, generate_character_sheet
from modules.scene_breakdown import breakdown_chapter
from modules.panel_breakdown import breakdown_scene
from modules.storyboard import generate_storyboard, export_storyboard_text
from modules.panel_generator import generate_panel_image
from modules.page_assembler import assemble_page, render_page, save_page
from modules.layout_selector import get_layout_for_page as select_dynamic_layout
from layouts import get_layout
import click

logger = logging.getLogger(__name__)


class Pipeline:
    def __init__(self, config: dict = None):
        """Initialize pipeline with configuration."""
        self.config = config or {}
        self.client = OpenRouterClient(OPENROUTER_API_KEY or "")
        self.state = PipelineState()
        self.state_path = None
        self.project_output_dir = None  # Project-specific output directory (e.g., "output/dorian-gray")
        # Check for non-interactive mode from config or environment variable
        self.non_interactive = self.config.get('non_interactive', False) or os.getenv('NON_INTERACTIVE', 'false').lower() == 'true'
    
    def _get_project_output_dir(self, book_id: str) -> str:
        """Get project-specific output directory path."""
        return f"output/{book_id}"
    
    def _checkpoint(self, phase_name: str, message: str = None) -> bool:
        """Prompt user to continue at a checkpoint."""
        if self.non_interactive:
            if message:
                logger.info(message)
            logger.info(f"✓ {phase_name} complete. Continuing automatically (non-interactive mode).")
            return True
        
        if message:
            click.echo(f"\n{message}")
        response = click.prompt(
            f"\n✓ {phase_name} complete. Continue to next phase?",
            type=click.Choice(['y', 'n', 'yes', 'no'], case_sensitive=False),
            default='y'
        )
        return response.lower() in ['y', 'yes']
    
    def run_ingestion(self, file_path: str) -> None:
        """Run ingestion module and update state."""
        logger.info(f"Stage: ingestion - Processing {file_path}...")
        try:
            book = ingest(file_path)
            self.state.book = book
            logger.info(f"  Extracted {len(book.chapters)} chapters")
            self.state.update_stage("ingestion", 0)
            if self.state_path:
                self.state.save(self.state_path)
                logger.debug(f"State saved to {self.state_path}")
            click.echo(f"\n✓ Ingestion complete: Extracted {len(book.chapters)} chapters")
        except Exception as e:
            logger.error(f"Error during ingestion: {e}", exc_info=True)
            raise
    
    def run_character_extraction(self) -> None:
        """Extract characters from book."""
        if not self.state.book:
            error_msg = "No book loaded. Run ingestion first."
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        logger.info("Stage: characters - Extracting characters...")
        try:
            characters = extract_characters(self.state.book, self.client)
            for char in characters:
                self.state.characters[char.name] = char
            
            logger.info(f"  Extracted {len(self.state.characters)} characters")
            self.state.update_stage("characters", len(self.state.characters))
            if self.state_path:
                self.state.save(self.state_path)
                logger.debug(f"State saved to {self.state_path}")
            click.echo(f"\n✓ Character extraction complete: Found {len(self.state.characters)} characters")
        except Exception as e:
            logger.error(f"Error during character extraction: {e}", exc_info=True)
            raise
    
    def run_character_sheets(self) -> None:
        """Generate character reference images."""
        style = self.config.get("style", DEFAULTS["style"])
        
        total = len(self.state.characters)
        generated = 0
        for char_name, character in self.state.characters.items():
            if char_name not in self.state.character_refs:
                logger.info(f"  Generating character sheet {generated + 1}/{total}: {char_name}...")
                try:
                    output_dir = self.project_output_dir or "output"
                    image_path = generate_character_sheet(character, style, self.client, output_dir)
                    self.state.character_refs[char_name] = image_path
                    generated += 1
                    if self.state_path:
                        self.state.save(self.state_path)
                        logger.debug(f"State saved to {self.state_path}")
                except Exception as e:
                    logger.error(f"Error generating character sheet for {char_name}: {e}", exc_info=True)
                    raise
        
        logger.info(f"  Generated {len(self.state.character_refs)} character sheets")
        self.state.update_stage("characters", len(self.state.character_refs))
        if self.state_path:
            self.state.save(self.state_path)
            logger.debug(f"State saved to {self.state_path}")
        click.echo(f"\n✓ Character sheets complete: Generated {len(self.state.character_refs)} reference images")
    
    def run_scene_breakdown(self, chapter_range: tuple = None) -> None:
        """Break down chapters into scenes."""
        if not self.state.book:
            error_msg = "No book loaded."
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        chapters_to_process = self.state.book.chapters
        if chapter_range:
            start, end = chapter_range
            chapters_to_process = chapters_to_process[start-1:end]
            logger.debug(f"Processing chapter range: {start}-{end}")
        
        logger.info(f"Stage: scenes - Breaking down {len(chapters_to_process)} chapters...")
        for i, chapter in enumerate(chapters_to_process):
            logger.info(f"  Processing chapter {i+1}/{len(chapters_to_process)}: {chapter.title}...")
            try:
                scenes = breakdown_chapter(chapter, self.state.characters, self.client)
                self.state.scenes.extend(scenes)
                logger.info(f"    Created {len(scenes)} scenes (total: {len(self.state.scenes)})")
                self.state.update_stage("scenes", len(self.state.scenes))
                if self.state_path:
                    self.state.save(self.state_path)
                    logger.debug(f"State saved to {self.state_path}")
            except Exception as e:
                logger.error(f"Error breaking down chapter {i+1} ({chapter.id}): {e}", exc_info=True)
                raise
        click.echo(f"\n✓ Scene breakdown complete: Created {len(self.state.scenes)} scenes")
    
    def run_panel_breakdown(self) -> None:
        """Break down scenes into panels."""
        # Use dynamic estimation by default, but allow override via config
        use_dynamic = self.config.get("use_dynamic_panel_estimation", True)
        fixed_panel_count = self.config.get("panels_per_scene", DEFAULTS["panels_per_scene"])
        
        logger.info(f"Stage: panels - Breaking down {len(self.state.scenes)} scenes...")
        if use_dynamic:
            logger.info("  Using dynamic panel count estimation based on word count and dialogue")
        else:
            logger.info(f"  Using fixed panel count: {fixed_panel_count} per scene")
        
        for i, scene in enumerate(self.state.scenes):
            # Check if scene already has panels
            existing_panels = [p for p in self.state.panels if p.scene_id == scene.id]
            if existing_panels:
                logger.debug(f"Scene {scene.id} already has {len(existing_panels)} panels, skipping")
                continue
            
            logger.info(f"  Processing scene {i+1}/{len(self.state.scenes)}...")
            try:
                # Use dynamic estimation or fixed count
                panel_count = None if use_dynamic else fixed_panel_count
                panels = breakdown_scene(scene, panel_count, self.client)
                
                # Assign global panel numbers (sequential across all scenes)
                current_global_number = len(self.state.panels) + 1
                for panel in panels:
                    panel.panel_number = current_global_number
                    current_global_number += 1
                
                self.state.panels.extend(panels)
                logger.info(f"    Created {len(panels)} panels (total: {len(self.state.panels)})")
                self.state.update_stage("panels", len(self.state.panels))
                if self.state_path:
                    self.state.save(self.state_path)
                    logger.debug(f"State saved to {self.state_path}")
            except Exception as e:
                logger.error(f"Error breaking down scene {i+1} ({scene.id}): {e}", exc_info=True)
                raise
        
        # Update character appearance tracking
        self._update_character_appearances()
        
        click.echo(f"\n✓ Panel breakdown complete: Created {len(self.state.panels)} panels")
    
    def run_storyboard(
        self,
        layout_name: str = None,
        layout_selector: callable = None,
        export_text: bool = True
    ) -> list[dict]:
        """
        Generate storyboard pages from panels.
        
        Args:
            layout_name: Layout to use (or None for dynamic selection)
            layout_selector: Optional function for per-page layout selection
            export_text: Also export text summary
        
        Returns:
            List of storyboard page info dicts
        """
        logger.info(f"Generating storyboard for {len(self.state.panels)} panels...")
        
        # Use config layout if not specified
        if layout_name is None and layout_selector is None:
            # Default to "dynamic" for storyboard (good balance of detail and overview)
            layout_name = "dynamic"
        
        # Generate visual storyboard
        output_dir = self.project_output_dir or "output"
        storyboard_pages = generate_storyboard(
            panels=self.state.panels,
            layout_name=layout_name,
            output_dir=output_dir,
            page_size=self.config.get("page_size"),
            layout_selector=layout_selector
        )
        
        # Export text summary
        if export_text:
            text_path = export_storyboard_text(
                panels=self.state.panels,
                output_dir=output_dir
            )
            print(f"Text summary exported: {text_path}")
        
        # Update state
        self.state.storyboard_pages = storyboard_pages
        self.state.update_stage("storyboard")
        
        print(f"Generated {len(storyboard_pages)} storyboard pages")
        
        # Save state
        if self.state_path:
            self.state.save(self.state_path)
            logger.debug(f"State saved to {self.state_path}")
        
        click.echo(f"\n✓ Storyboard complete: Generated {len(storyboard_pages)} storyboard pages")
        
        # Checkpoint - allow review before image generation
        if not self.config.get("non_interactive", False) and not self.non_interactive:
            response = click.prompt(
                "\nReview storyboard. Continue to image generation?",
                type=click.Choice(['y', 'n', 'yes', 'no'], case_sensitive=False),
                default='y'
            )
            if response.lower() not in ['y', 'yes']:
                click.echo("Pipeline paused. Resume with: python3 main.py resume --state <path>")
                return storyboard_pages
        
        return storyboard_pages
    
    def _update_character_appearances(self) -> None:
        """Update appears_in_panels list for each character based on panel data."""
        logger.debug("Updating character appearance tracking...")
        
        # Initialize appears_in_panels for all characters if not present
        for char_name, character in self.state.characters.items():
            if character.appears_in_panels is None:
                character.appears_in_panels = []
        
        # Track which panels each character appears in
        for panel in self.state.panels:
            for char_name in panel.characters:
                if char_name in self.state.characters:
                    char = self.state.characters[char_name]
                    if panel.id not in char.appears_in_panels:
                        char.appears_in_panels.append(panel.id)
        
        # Log summary
        for char_name, character in self.state.characters.items():
            if character.appears_in_panels:
                logger.debug(f"Character {char_name} appears in {len(character.appears_in_panels)} panels")
        
        if self.state_path:
            self.state.save(self.state_path)
            logger.debug("State saved with updated character appearances")
    
    def dryrun_image_generation(self) -> dict:
        """Calculate LLM/API calls required for image generation (dry run)."""
        panels_to_generate = [p for p in self.state.panels if not p.image_path]
        total_panels = len(panels_to_generate)
        
        # Each panel requires 1 image generation API call
        image_api_calls = total_panels
        
        # Count panels with existing images
        panels_with_images = len([p for p in self.state.panels if p.image_path])
        
        return {
            "total_panels": len(self.state.panels),
            "panels_with_images": panels_with_images,
            "panels_to_generate": total_panels,
            "image_api_calls": image_api_calls,
        }
    
    def run_panel_generation(self) -> None:
        """Generate images for panels without image_path."""
        import time
        style = self.config.get("style", DEFAULTS["style"])
        delay = self.config.get("image_generation_delay", DEFAULTS.get("image_generation_delay", 2.0))
        
        panels_to_generate = [p for p in self.state.panels if not p.image_path]
        total = len(panels_to_generate)
        
        # Statistics tracking
        successful = 0
        failed = 0
        failed_panels = []
        
        logger.info(f"Stage: images - Generating {total} panel images...")
        logger.info(f"Using delay of {delay}s between requests to avoid rate limiting")
        
        for i, panel in enumerate(panels_to_generate):
            logger.info(f"  Generating panel {i+1}/{total}: {panel.id}...")
            
            # Pass full characters dictionary to allow name normalization
            # The build_image_prompt function will normalize partial names to full names
            char_refs = self.state.characters
            
            try:
                output_dir = self.project_output_dir or "output"
                start_time = time.time()
                generate_panel_image(panel, char_refs, style, self.client, output_dir)
                elapsed = time.time() - start_time
                successful += 1
                generated = len([p for p in self.state.panels if p.image_path])
                logger.info(f"    ✓ Success ({elapsed:.1f}s) - {successful} successful, {failed} failed")
                self.state.update_stage("images", generated)
                if self.state_path:
                    self.state.save(self.state_path)
                    logger.debug(f"State saved to {self.state_path}")
            except Exception as e:
                failed += 1
                failed_panels.append(panel.id)
                logger.error(f"    ✗ Failed: {e}")
                logger.error(f"Error generating image for panel {panel.id}: {e}", exc_info=True)
                # Continue with next panel instead of raising
                logger.warning(f"Continuing with next panel despite error for {panel.id}")
            
            # Add delay between requests (except after the last one)
            if i < total - 1:
                logger.debug(f"Waiting {delay}s before next request...")
                time.sleep(delay)
        
        # Summary logging
        total_generated = len([p for p in self.state.panels if p.image_path])
        logger.info("="*60)
        logger.info("IMAGE GENERATION SUMMARY")
        logger.info("="*60)
        logger.info(f"Total panels to generate: {total}")
        logger.info(f"Successfully generated: {successful}")
        logger.info(f"Failed: {failed}")
        logger.info(f"Total panels with images: {total_generated}")
        if failed_panels:
            logger.warning(f"Failed panel IDs: {', '.join(failed_panels)}")
        logger.info("="*60)
        
        click.echo(f"\n✓ Image generation complete: Generated {successful} panel images ({failed} failed)")
        if failed_panels:
            click.echo(f"⚠ Failed panels: {', '.join(failed_panels)}")
    
    def run_page_assembly(self, layout_name=None, layout_per_page=None, dynamic_layout=False) -> None:
        """Assemble panels into pages.
        
        Args:
            layout_name: Single layout name (string) to use for all pages. Defaults to config or DEFAULTS.
            layout_per_page: Optional. Can be:
                - A list of layout names (one per page), e.g. ["5_feature_top", "cinematic", "single"]
                - A function(page_number) -> layout_name, e.g. lambda n: "4_grid" if n % 2 == 0 else "cinematic"
                - Special value "dynamic" to enable content-aware layout selection
                - If None and layout_name is None, uses default from config (5_feature_top)
            dynamic_layout: If True, uses content-aware layout selection based on panel characteristics.
                          Overrides layout_name and layout_per_page if set.
        
        Examples:
            # Use same layout for all pages
            pipeline.run_page_assembly(layout_name="5_feature_top")
            
            # Use different layout per page (list)
            pipeline.run_page_assembly(layout_per_page=["5_feature_top", "cinematic", "single"])
            
            # Use function to determine layout per page
            pipeline.run_page_assembly(layout_per_page=lambda n: "5_feature_top" if n <= 5 else "cinematic")
            
            # Use dynamic content-aware layout selection
            pipeline.run_page_assembly(dynamic_layout=True)
            # Or via layout_per_page
            pipeline.run_page_assembly(layout_per_page="dynamic")
        """
        page_size = self.config.get("page_size", DEFAULTS["page_size"])
        panels_with_images = [p for p in self.state.panels if p.image_path]
        
        # Enable dynamic layout if requested
        if dynamic_layout or layout_per_page == "dynamic":
            use_dynamic = True
            layout_per_page = None
            layout_name = None
        else:
            use_dynamic = False
        
        # Determine layout configuration
        if use_dynamic:
            # Dynamic content-aware layout selection
            # Strategy: Look ahead at available panels, group them intelligently, then select layout
            # For now, we'll use a simple approach: group by scene boundaries when possible,
            # otherwise use flexible grouping of 3-6 panels, then select best layout
            
            # Track previous layouts for variety rule
            previous_layouts = []
            
            def get_layout_for_page(page_num, available_panels):
                """Select layout based on panel content.
                
                Groups panels intelligently (by scene when possible), then selects best layout.
                Enforces variety rule: no more than 2 consecutive pages with same layout.
                """
                if not available_panels:
                    return DEFAULTS["layout"]
                
                # Try to group by scene boundaries first
                # If we have a scene boundary within the next 6 panels, prefer that
                current_scene_id = available_panels[0].scene_id if available_panels else None
                chunk_size = 6
                
                # Find scene boundary within reasonable range
                for i, panel in enumerate(available_panels[:6], 1):
                    if panel.scene_id != current_scene_id:
                        chunk_size = i
                        break
                
                # If no scene boundary, use content-aware chunking (3-6 panels)
                # We'll select layout based on available panels, preferring layouts that match our chunk size
                chunk_panels = available_panels[:chunk_size]
                
                # Select layout based on content of chunk with variety control
                selected = select_dynamic_layout(
                    chunk_panels,
                    page_number=page_num,
                    scenes=self.state.scenes,
                    previous_layouts=previous_layouts
                )
                
                logger.debug(f"Dynamic layout selection for page {page_num}: {selected} (based on {len(chunk_panels)} panels, scene grouping)")
                
                # Track this layout for variety rule
                previous_layouts.append(selected)
                
                return selected
            
            # We'll call get_layout_for_page during the loop with available panels
            get_layout_func = get_layout_for_page
        elif layout_per_page is not None:
            # Per-page layout specified
            if callable(layout_per_page):
                # Function that returns layout name per page
                # For backward compatibility, wrap to handle the old signature
                def get_layout_for_page(page_num, available_panels=None):
                    return layout_per_page(page_num)
                get_layout_func = get_layout_for_page
            elif isinstance(layout_per_page, (list, tuple)):
                # List of layout names
                layout_list = layout_per_page
                def get_layout_for_page(page_num, available_panels=None):
                    idx = page_num - 1
                    if idx < len(layout_list):
                        return layout_list[idx]
                    # Fallback to last layout if more pages than layouts
                    return layout_list[-1] if layout_list else DEFAULTS["layout"]
                get_layout_func = get_layout_for_page
            else:
                raise ValueError("layout_per_page must be a list/tuple of layout names, 'dynamic', or a function")
        else:
            # Single layout for all pages
            if layout_name is None:
                layout_name = self.config.get("layout", DEFAULTS["layout"])
            
            # Validate layout
            try:
                default_layout = get_layout(layout_name)
                logger.debug(f"Using default layout: {layout_name} ({default_layout.panel_count} panels per page)")
            except Exception as e:
                error_msg = f"Failed to get layout {layout_name}: {e}"
                logger.error(error_msg)
                raise
            
            # Create function that returns same layout for all pages
            def get_layout_for_page(page_num, available_panels=None):
                return layout_name
            get_layout_func = get_layout_for_page
        
        # Group panels into pages
        # We need to determine page count dynamically based on layouts
        page_number = 1
        panel_index = 0
        pages_created = []
        
        logger.info(f"Stage: assembly - Assembling pages from {len(panels_with_images)} panels...")
        if use_dynamic:
            logger.info("Using dynamic content-aware layout selection")
        
        while panel_index < len(panels_with_images):
            # Get available panels for this page
            available_panels = panels_with_images[panel_index:]
            
            # Get layout for this page (pass available panels for dynamic selection)
            current_layout_name = get_layout_func(page_number, available_panels)
            try:
                current_layout = get_layout(current_layout_name)
            except Exception as e:
                error_msg = f"Failed to get layout {current_layout_name} for page {page_number}: {e}"
                logger.error(error_msg)
                raise
            
            # Get panels for this page based on layout's panel_count
            panel_count = current_layout.panel_count
            
            # For dynamic selection, determine panel grouping first, then use that
            if use_dynamic:
                # Group panels intelligently (same logic as in get_layout_for_page)
                current_scene_id = available_panels[0].scene_id if available_panels else None
                chunk_size = min(6, len(available_panels))
                
                # Find scene boundary within reasonable range
                for i, panel in enumerate(available_panels[:6], 1):
                    if panel.scene_id != current_scene_id:
                        chunk_size = i
                        break
                
                # Use the chunk size, but don't exceed the layout's capacity
                # If chunk is larger than layout capacity, use layout capacity
                # If chunk is smaller, prefer matching layout, but if we already selected a layout,
                # use the smaller chunk (layout will handle fewer panels gracefully)
                panel_count = min(chunk_size, panel_count, len(available_panels))
            else:
                # For non-dynamic, use layout's panel_count as-is
                panel_count = min(panel_count, len(available_panels))
            
            page_panels = panels_with_images[panel_index:panel_index + panel_count]
            
            if not page_panels:
                break
            
            logger.info(f"  Assembling page {page_number} with layout '{current_layout_name}' ({len(page_panels)} panels)...")
            
            try:
                # Assemble page
                page = assemble_page(page_panels, current_layout_name, page_number)
                
                # Render page (will use page.layout_name internally)
                # If we have fewer panels than layout expects, the layout will handle it gracefully
                page_image = render_page(page, page_panels, current_layout, page_size)
                
                # Save page
                output_dir = self.project_output_dir or "output"
                save_page(page, page_image, output_dir)
                
                self.state.pages.append(page)
                pages_created.append(page)
                self.state.update_stage("assembly", len(self.state.pages))
                if self.state_path:
                    self.state.save(self.state_path)
                    logger.debug(f"State saved to {self.state_path}")
            except Exception as e:
                logger.error(f"Error assembling page {page_number}: {e}", exc_info=True)
                raise
            
            panel_index += len(page_panels)
            page_number += 1
        
        click.echo(f"\n✓ Page assembly complete: Created {len(pages_created)} pages")
    
    def run_full(self, file_path: str, layout: str = None) -> None:
        """Run full pipeline."""
        layout_name = layout or self.config.get("layout", DEFAULTS["layout"])
        
        # Set project output directory and state path
        book_id = Path(file_path).stem.lower().replace(' ', '_')
        self.project_output_dir = self._get_project_output_dir(book_id)
        self.state_path = f"{self.project_output_dir}/state/{book_id}_state.json"
        
        # Phase 1: Ingestion
        self.run_ingestion(file_path)
        if not self._checkpoint("Ingestion"):
            click.echo("Pipeline stopped by user.")
            return
        
        # Phase 2: Character Extraction
        self.run_character_extraction()
        if not self._checkpoint("Character Extraction"):
            click.echo("Pipeline stopped by user.")
            return
        
        # Phase 3: Character Sheets
        self.run_character_sheets()
        if not self._checkpoint("Character Sheets"):
            click.echo("Pipeline stopped by user.")
            return
        
        # Phase 4: Scene Breakdown
        self.run_scene_breakdown()
        if not self._checkpoint("Scene Breakdown"):
            click.echo("Pipeline stopped by user.")
            return
        
        # Phase 5: Panel Breakdown
        self.run_panel_breakdown()
        if not self._checkpoint("Panel Breakdown"):
            click.echo("Pipeline stopped by user.")
            return
        
        # Phase 6: Storyboard
        self.run_storyboard(layout_name=layout_name)
        # Note: run_storyboard has its own checkpoint
        if self.state.current_stage == "storyboard":
            # Pipeline was paused for storyboard review
            return
        
        # Phase 7: Image Generation (with dryrun)
        dryrun_results = self.dryrun_image_generation()
        click.echo("\n" + "="*60)
        click.echo("IMAGE GENERATION DRYRUN")
        click.echo("="*60)
        click.echo(f"Total panels: {dryrun_results['total_panels']}")
        click.echo(f"Panels with existing images: {dryrun_results['panels_with_images']}")
        click.echo(f"Panels to generate: {dryrun_results['panels_to_generate']}")
        click.echo(f"Image API calls required: {dryrun_results['image_api_calls']}")
        click.echo("="*60)
        
        if not self._checkpoint("Image Generation", "Ready to generate images. This will make API calls."):
            click.echo("Pipeline stopped by user.")
            return
        
        self.run_panel_generation()
        if not self._checkpoint("Image Generation"):
            click.echo("Pipeline stopped by user.")
            return
        
        # Phase 8: Page Assembly
        self.run_page_assembly(layout_name)
    
    def _filter_chapters(self, max_chapters: int = None) -> None:
        """Filter state to only include scenes/panels from the first N chapters."""
        if not max_chapters:
            return
        
        # Determine chapter IDs to keep (ch1, ch2, ch3, etc.)
        chapters_to_keep = [f"ch{i}" for i in range(1, max_chapters + 1)]
        logger.info(f"Filtering to chapters: {chapters_to_keep}")
        
        # Filter scenes - handle both Pydantic models and dicts
        original_scene_count = len(self.state.scenes)
        filtered_scenes = []
        for s in self.state.scenes:
            # Handle both Pydantic models and dicts
            chapter_id = s.chapter_id if hasattr(s, 'chapter_id') else s.get('chapter_id', '')
            if any(chapter_id.startswith(ch) for ch in chapters_to_keep):
                filtered_scenes.append(s)
        self.state.scenes = filtered_scenes
        logger.info(f"Filtered scenes: {original_scene_count} -> {len(filtered_scenes)}")
        
        # Filter panels based on filtered scenes
        filtered_scene_ids = set()
        for s in filtered_scenes:
            scene_id = s.id if hasattr(s, 'id') else s.get('id')
            filtered_scene_ids.add(scene_id)
        
        original_panel_count = len(self.state.panels)
        filtered_panels = []
        for p in self.state.panels:
            scene_id = p.scene_id if hasattr(p, 'scene_id') else p.get('scene_id')
            if scene_id in filtered_scene_ids:
                filtered_panels.append(p)
        self.state.panels = filtered_panels
        logger.info(f"Filtered panels: {original_panel_count} -> {len(filtered_panels)}")
        
        # Filter pages that reference filtered panels
        filtered_panel_ids = set()
        for p in filtered_panels:
            panel_id = p.id if hasattr(p, 'id') else p.get('id')
            filtered_panel_ids.add(panel_id)
        
        original_page_count = len(self.state.pages)
        filtered_pages = []
        for page in self.state.pages:
            panel_ids = page.panel_ids if hasattr(page, 'panel_ids') else page.get('panel_ids', [])
            if all(panel_id in filtered_panel_ids for panel_id in panel_ids):
                filtered_pages.append(page)
        self.state.pages = filtered_pages
        logger.info(f"Filtered pages: {original_page_count} -> {len(filtered_pages)}")
    
    def resume(self, state_path: str, max_chapters: int = None) -> None:
        """Resume pipeline from saved state.
        
        Args:
            state_path: Path to state file
            max_chapters: If provided, filter to only process first N chapters
        """
        logger.info(f"Resuming pipeline from state: {state_path}")
        try:
            self.state = PipelineState.load(state_path)
            self.state_path = state_path
            # Extract project output directory from state path
            # State path format: output/{book_id}/state/{book_id}_state.json
            # or legacy: output/state/{book_id}_state.json
            state_path_obj = Path(state_path)
            state_path_parts = state_path_obj.parts
            
            if "state" in state_path_parts:
                state_index = state_path_parts.index("state")
                if state_index > 0 and state_path_parts[state_index - 1] != "output":
                    # New format: output/{book_id}/state/...
                    self.project_output_dir = "/".join(state_path_parts[:state_index])
                    self.state_path = state_path  # Keep existing path
                else:
                    # Legacy format: output/state/{book_id}_state.json
                    # Extract book_id from filename and create project dir
                    book_id = state_path_obj.stem.replace("_state", "")
                    self.project_output_dir = self._get_project_output_dir(book_id)
                    # Update state_path to new location
                    self.state_path = f"{self.project_output_dir}/state/{book_id}_state.json"
                    logger.info(f"Legacy state file detected. Migrating to: {self.state_path}")
                    # Save state to new location
                    self.state.save(self.state_path)
            else:
                # Fallback: try to infer from path
                self.project_output_dir = str(state_path_obj.parent.parent)
                self.state_path = state_path
            logger.info(f"Project output directory: {self.project_output_dir}")
            logger.info(f"State loaded: stage={self.state.current_stage}, index={self.state.current_index}")
        except Exception as e:
            error_msg = f"Failed to load state from {state_path}: {e}"
            logger.error(error_msg)
            raise
        
        # Filter to specified chapters if requested
        if max_chapters:
            self._filter_chapters(max_chapters)
            # Save filtered state
            if self.state_path:
                self.state.save(self.state_path)
                logger.info(f"Filtered state saved to {self.state_path}")
        
        stage = self.state.current_stage
        layout_name = self.config.get("layout", DEFAULTS["layout"])
        
        if stage == "ingestion":
            logger.info("Resuming from ingestion stage")
            self.run_character_extraction()
            if not self._checkpoint("Character Extraction"):
                click.echo("Pipeline stopped by user.")
                return
            self.run_character_sheets()
            if not self._checkpoint("Character Sheets"):
                click.echo("Pipeline stopped by user.")
                return
            self.run_scene_breakdown()
            if not self._checkpoint("Scene Breakdown"):
                click.echo("Pipeline stopped by user.")
                return
            self.run_panel_breakdown()
            if not self._checkpoint("Panel Breakdown"):
                click.echo("Pipeline stopped by user.")
                return
            self.run_storyboard(layout_name=layout_name)
            if self.state.current_stage == "storyboard":
                # Pipeline was paused for storyboard review
                return
            # Dryrun before image generation
            dryrun_results = self.dryrun_image_generation()
            click.echo("\n" + "="*60)
            click.echo("IMAGE GENERATION DRYRUN")
            click.echo("="*60)
            click.echo(f"Total panels: {dryrun_results['total_panels']}")
            click.echo(f"Panels with existing images: {dryrun_results['panels_with_images']}")
            click.echo(f"Panels to generate: {dryrun_results['panels_to_generate']}")
            click.echo(f"Image API calls required: {dryrun_results['image_api_calls']}")
            click.echo("="*60)
            if not self._checkpoint("Image Generation", "Ready to generate images. This will make API calls."):
                click.echo("Pipeline stopped by user.")
                return
            self.run_panel_generation()
            if not self._checkpoint("Image Generation"):
                click.echo("Pipeline stopped by user.")
                return
            self.run_page_assembly(layout_name)
        elif stage == "characters":
            logger.info("Resuming from characters stage")
            # Check if character sheets are complete
            if len(self.state.character_refs) < len(self.state.characters):
                self.run_character_sheets()
                if not self._checkpoint("Character Sheets"):
                    click.echo("Pipeline stopped by user.")
                    return
            else:
                click.echo(f"\n✓ Character sheets already complete: {len(self.state.character_refs)} reference images")
            self.run_scene_breakdown()
            if not self._checkpoint("Scene Breakdown"):
                click.echo("Pipeline stopped by user.")
                return
            self.run_panel_breakdown()
            if not self._checkpoint("Panel Breakdown"):
                click.echo("Pipeline stopped by user.")
                return
            self.run_storyboard(layout_name=layout_name)
            if self.state.current_stage == "storyboard":
                # Pipeline was paused for storyboard review
                return
            # Dryrun before image generation
            dryrun_results = self.dryrun_image_generation()
            click.echo("\n" + "="*60)
            click.echo("IMAGE GENERATION DRYRUN")
            click.echo("="*60)
            click.echo(f"Total panels: {dryrun_results['total_panels']}")
            click.echo(f"Panels with existing images: {dryrun_results['panels_with_images']}")
            click.echo(f"Panels to generate: {dryrun_results['panels_to_generate']}")
            click.echo(f"Image API calls required: {dryrun_results['image_api_calls']}")
            click.echo("="*60)
            if not self._checkpoint("Image Generation", "Ready to generate images. This will make API calls."):
                click.echo("Pipeline stopped by user.")
                return
            self.run_panel_generation()
            if not self._checkpoint("Image Generation"):
                click.echo("Pipeline stopped by user.")
                return
            self.run_page_assembly(layout_name)
        elif stage == "scenes":
            logger.info("Resuming from scenes stage")
            self.run_panel_breakdown()
            if not self._checkpoint("Panel Breakdown"):
                click.echo("Pipeline stopped by user.")
                return
            self.run_storyboard(layout_name=layout_name)
            if self.state.current_stage == "storyboard":
                # Pipeline was paused for storyboard review
                return
            # Dryrun before image generation
            dryrun_results = self.dryrun_image_generation()
            click.echo("\n" + "="*60)
            click.echo("IMAGE GENERATION DRYRUN")
            click.echo("="*60)
            click.echo(f"Total panels: {dryrun_results['total_panels']}")
            click.echo(f"Panels with existing images: {dryrun_results['panels_with_images']}")
            click.echo(f"Panels to generate: {dryrun_results['panels_to_generate']}")
            click.echo(f"Image API calls required: {dryrun_results['image_api_calls']}")
            click.echo("="*60)
            if not self._checkpoint("Image Generation", "Ready to generate images. This will make API calls."):
                click.echo("Pipeline stopped by user.")
                return
            self.run_panel_generation()
            if not self._checkpoint("Image Generation"):
                click.echo("Pipeline stopped by user.")
                return
            self.run_page_assembly(layout_name)
        elif stage == "panels":
            logger.info("Resuming from panels stage")
            self.run_storyboard(layout_name=layout_name)
            if self.state.current_stage == "storyboard":
                # Pipeline was paused for storyboard review
                return
            # Dryrun before image generation
            dryrun_results = self.dryrun_image_generation()
            click.echo("\n" + "="*60)
            click.echo("IMAGE GENERATION DRYRUN")
            click.echo("="*60)
            click.echo(f"Total panels: {dryrun_results['total_panels']}")
            click.echo(f"Panels with existing images: {dryrun_results['panels_with_images']}")
            click.echo(f"Panels to generate: {dryrun_results['panels_to_generate']}")
            click.echo(f"Image API calls required: {dryrun_results['image_api_calls']}")
            click.echo("="*60)
            if not self._checkpoint("Image Generation", "Ready to generate images. This will make API calls."):
                click.echo("Pipeline stopped by user.")
                return
            self.run_panel_generation()
            if not self._checkpoint("Image Generation"):
                click.echo("Pipeline stopped by user.")
                return
            self.run_page_assembly(layout_name)
        elif stage == "storyboard":
            logger.info("Resuming from storyboard stage")
            # Dryrun before image generation
            dryrun_results = self.dryrun_image_generation()
            click.echo("\n" + "="*60)
            click.echo("IMAGE GENERATION DRYRUN")
            click.echo("="*60)
            click.echo(f"Total panels: {dryrun_results['total_panels']}")
            click.echo(f"Panels with existing images: {dryrun_results['panels_with_images']}")
            click.echo(f"Panels to generate: {dryrun_results['panels_to_generate']}")
            click.echo(f"Image API calls required: {dryrun_results['image_api_calls']}")
            click.echo("="*60)
            if not self._checkpoint("Image Generation", "Ready to generate images. This will make API calls."):
                click.echo("Pipeline stopped by user.")
                return
            self.run_panel_generation()
            if not self._checkpoint("Image Generation"):
                click.echo("Pipeline stopped by user.")
                return
            self.run_page_assembly(layout_name)
        elif stage == "images":
            logger.info("Resuming from images stage")
            # Check if there are panels without images
            panels_to_generate = [p for p in self.state.panels if not p.image_path]
            if panels_to_generate:
                # Dryrun before image generation
                dryrun_results = self.dryrun_image_generation()
                click.echo("\n" + "="*60)
                click.echo("IMAGE GENERATION DRYRUN")
                click.echo("="*60)
                click.echo(f"Total panels: {dryrun_results['total_panels']}")
                click.echo(f"Panels with existing images: {dryrun_results['panels_with_images']}")
                click.echo(f"Panels to generate: {dryrun_results['panels_to_generate']}")
                click.echo(f"Image API calls required: {dryrun_results['image_api_calls']}")
                click.echo("="*60)
                if not self._checkpoint("Image Generation", "Ready to generate images. This will make API calls."):
                    click.echo("Pipeline stopped by user.")
                    return
                self.run_panel_generation()
                if not self._checkpoint("Image Generation"):
                    click.echo("Pipeline stopped by user.")
                    return
            self.run_page_assembly(layout_name)
        elif stage == "assembly":
            logger.info("Pipeline already complete")
            click.echo("Pipeline already complete!")
            # Already complete
            pass
        else:
            logger.warning(f"Unknown stage: {stage}, attempting to continue from next stage")
