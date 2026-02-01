from dotenv import load_dotenv
load_dotenv()  # Load .env before any other imports that need environment variables

import click
from pathlib import Path
from pipeline import Pipeline
from config.settings import DEFAULTS
from core.logger import setup_logging


@click.group()
@click.option('--verbose', is_flag=True, help='Enable verbose output')
@click.option('--log-file', type=click.Path(), help='Path to log file (optional)')
@click.pass_context
def cli(ctx, verbose, log_file):
    """Comic Generator CLI."""
    ctx.ensure_object(dict)
    ctx.obj['verbose'] = verbose
    # Setup logging
    log_path = str(log_file) if log_file else None
    setup_logging(verbose=verbose, log_file=log_path)


@cli.command()
@click.option('--input', required=True, type=click.Path(exists=True), help='Input text file path')
@click.option('--style', default=DEFAULTS['style'], help='Art style (default: western comic)')
@click.option('--layout', default=DEFAULTS['layout'], help='Layout name (default: 5_feature_top)')
@click.option('--chapters', help='Chapter range (e.g., 1-5)')
@click.option('--non-interactive', '--yes', is_flag=True, help='Run without interactive prompts (auto-answer yes)')
@click.pass_context
def generate(ctx, input, style, layout, chapters, non_interactive):
    """Generate comic from text file."""
    import logging
    logger = logging.getLogger(__name__)
    
    logger.info(f"Generating comic from {input}")
    logger.info(f"Style: {style}, Layout: {layout}")
    
    config = {
        "style": style,
        "layout": layout,
        "non_interactive": non_interactive,
    }
    
    pipeline = Pipeline(config)
    
    try:
        pipeline.run_full(input, layout)
        logger.info("Comic generation complete!")
        click.echo("Comic generation complete!")
    except Exception as e:
        logger.error(f"Comic generation failed: {e}", exc_info=True)
        click.echo(f"Error: {e}", err=True)
        raise click.Abort()


@cli.command()
@click.option('--state', required=True, type=click.Path(exists=True), help='State file path')
@click.option('--non-interactive', '--yes', is_flag=True, help='Run without interactive prompts (auto-answer yes)')
@click.option('--chapters', type=int, help='Limit processing to first N chapters (e.g., --chapters 3)')
@click.pass_context
def resume(ctx, state, non_interactive, chapters):
    """Resume pipeline from saved state."""
    import logging
    logger = logging.getLogger(__name__)
    
    logger.info(f"Resuming from {state}")
    if chapters:
        logger.info(f"Limiting to first {chapters} chapters")
    
    config = {
        "non_interactive": non_interactive,
    }
    pipeline = Pipeline(config)
    
    try:
        pipeline.resume(state, max_chapters=chapters)
        logger.info("Pipeline resumed and completed!")
        click.echo("Pipeline resumed and completed!")
    except Exception as e:
        logger.error(f"Pipeline resume failed: {e}", exc_info=True)
        click.echo(f"Error: {e}", err=True)
        raise click.Abort()


@cli.command()
@click.option('--input', required=True, type=click.Path(exists=True), help='Input text file path')
@click.option('--non-interactive', '--yes', is_flag=True, help='Run without interactive prompts (auto-answer yes)')
@click.pass_context
def characters(ctx, input, non_interactive):
    """Extract and generate character references only."""
    import logging
    logger = logging.getLogger(__name__)
    
    logger.info(f"Extracting characters from {input}")
    
    config = {
        "non_interactive": non_interactive,
    }
    pipeline = Pipeline(config)
    
    try:
        # Set project output directory and state path for characters command
        book_id = Path(input).stem.lower().replace(' ', '_')
        pipeline.project_output_dir = pipeline._get_project_output_dir(book_id)
        pipeline.state_path = f"{pipeline.project_output_dir}/state/{book_id}_state.json"
        
        pipeline.run_ingestion(input)
        logger.info("Ingestion complete")
        if not pipeline._checkpoint("Ingestion"):
            click.echo("Pipeline stopped by user.")
            return
        
        pipeline.run_character_extraction()
        logger.info(f"Extracted {len(pipeline.state.characters)} characters")
        if not pipeline._checkpoint("Character Extraction"):
            click.echo("Pipeline stopped by user.")
            return
        
        pipeline.run_character_sheets()
        logger.info(f"Generated {len(pipeline.state.character_refs)} character sheets")
        click.echo(f"\n✓ Character extraction complete: Generated {len(pipeline.state.character_refs)} character sheets")
    except Exception as e:
        logger.error(f"Character extraction failed: {e}", exc_info=True)
        click.echo(f"Error: {e}", err=True)
        raise click.Abort()


@cli.command()
@click.option('--state', required=True, type=click.Path(exists=True), help='Path to pipeline state file')
@click.option('--layout', default=None, help='Layout template name (e.g., grid_2x2, grid_3x2, cinematic)')
@click.option('--smart-layouts', is_flag=True, help='Use smart layout selection based on panel content')
@click.option('--no-text', is_flag=True, help='Skip text summary export')
@click.pass_context
def storyboard(ctx, state, layout, smart_layouts, no_text):
    """Generate storyboard from existing panel breakdown.
    
    Examples:
      # Use single layout for all pages
      python3 main.py storyboard --state <path> --layout grid_3x2
      
      # Use smart content-aware layout selection
      python3 main.py storyboard --state <path> --smart-layouts
    """
    import logging
    from core.state import PipelineState
    from modules.storyboard import generate_storyboard, export_storyboard_text, smart_layout_selector
    from pathlib import Path as PathlibPath
    
    logger = logging.getLogger(__name__)
    
    logger.info(f"Generating storyboard from state: {state}")
    
    try:
        # Load state directly (don't use resume which continues the pipeline)
        pipeline_state = PipelineState.load(state)
        
        # Check if panels exist
        if not pipeline_state.panels:
            click.echo("Error: No panels found in state. Run panel breakdown first.", err=True)
            raise click.Abort()
        
        # Determine output directory from state path
        state_path_obj = PathlibPath(state)
        state_path_parts = state_path_obj.parts
        
        if "state" in state_path_parts:
            state_index = state_path_parts.index("state")
            output_dir = "/".join(state_path_parts[:state_index])
        else:
            output_dir = str(state_path_obj.parent.parent)
        
        # Determine layout strategy
        layout_selector = None
        layout_name = layout
        
        if smart_layouts:
            click.echo(f"Generating storyboard for {len(pipeline_state.panels)} panels with smart layout selection...")
            layout_selector = smart_layout_selector
            layout_name = None
        else:
            if not layout_name:
                layout_name = "dynamic"  # Default to dynamic layout
            click.echo(f"Generating storyboard for {len(pipeline_state.panels)} panels using '{layout_name}' layout...")
        
        # Generate visual storyboard
        storyboard_pages = generate_storyboard(
            panels=pipeline_state.panels,
            layout_name=layout_name,
            output_dir=output_dir,
            page_size=None,  # Use default
            layout_selector=layout_selector
        )
        
        click.echo(f"Generated {len(storyboard_pages)} storyboard pages")
        
        # Show layout summary
        if smart_layouts:
            layout_counts = {}
            for page in storyboard_pages:
                layout_counts[page['layout']] = layout_counts.get(page['layout'], 0) + 1
            click.echo("Layout distribution:")
            for layout, count in sorted(layout_counts.items()):
                click.echo(f"  {layout}: {count} pages")
        
        # Export text summary
        if not no_text:
            text_path = export_storyboard_text(
                panels=pipeline_state.panels,
                output_dir=output_dir
            )
            click.echo(f"Text summary exported: {text_path}")
        
        click.echo(f"\n✓ Storyboard saved to: {output_dir}/storyboard/")
        logger.info(f"Storyboard generation complete")
    except Exception as e:
        logger.error(f"Storyboard generation failed: {e}", exc_info=True)
        click.echo(f"Error: {e}", err=True)
        raise click.Abort()


if __name__ == '__main__':
    cli()
