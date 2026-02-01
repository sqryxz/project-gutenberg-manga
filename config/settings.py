import os

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

MODELS = {
    "llm": os.getenv("MODELS_LLM", "anthropic/claude-sonnet-4"),
    "image": os.getenv("MODELS_IMAGE", "openai/dall-e-3"),
}

DEFAULTS = {
    "layout": os.getenv("DEFAULTS_LAYOUT", "5_feature_top"),
    "style": os.getenv("DEFAULTS_STYLE", "manga"),
    "page_size": (
        int(os.getenv("DEFAULTS_PAGE_SIZE_WIDTH", "2480")),
        int(os.getenv("DEFAULTS_PAGE_SIZE_HEIGHT", "3508"))
    ),  # A4 at 300dpi
    "panels_per_scene": int(os.getenv("DEFAULTS_PANELS_PER_SCENE", "4")),
    "image_generation_delay": float(os.getenv("IMAGE_GENERATION_DELAY", "2.0")),  # Delay in seconds between image generation requests
}
