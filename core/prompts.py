from pathlib import Path


def load_prompt(name: str, **kwargs) -> str:
    """Load a prompt template from prompts directory and format it with provided kwargs."""
    prompts_dir = Path(__file__).parent.parent / "prompts"
    prompt_path = prompts_dir / f"{name}.txt"
    
    if not prompt_path.exists():
        raise FileNotFoundError(f"Prompt file not found: {prompt_path}")
    
    template = prompt_path.read_text(encoding='utf-8')
    return template.format(**kwargs)
