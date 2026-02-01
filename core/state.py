from pydantic import BaseModel
from typing import Optional
from pathlib import Path
from models import Book, Character, Scene, Panel, Page


class PipelineState(BaseModel):
    book: Optional[Book] = None
    characters: dict[str, Character] = {}
    character_refs: dict[str, str] = {}
    scenes: list[Scene] = []
    panels: list[Panel] = []
    storyboard_pages: list[dict] = []  # [{"page_number", "layout", "panel_ids", "path"}]
    pages: list[Page] = []
    current_stage: str = "ingestion"
    current_index: int = 0

    def save(self, path: str) -> None:
        """Save state to JSON file, creating parent directories if needed."""
        path_obj = Path(path)
        path_obj.parent.mkdir(parents=True, exist_ok=True)
        path_obj.write_text(self.model_dump_json(indent=2))

    @classmethod
    def load(cls, path: str) -> "PipelineState":
        """Load state from JSON file."""
        path_obj = Path(path)
        json_data = path_obj.read_text()
        return cls.model_validate_json(json_data)

    def update_stage(self, stage: str, index: int = 0) -> None:
        """Update current stage and index."""
        self.current_stage = stage
        self.current_index = index


# Stage order for pipeline progression
STAGE_ORDER = [
    "ingestion",
    "characters", 
    "character_sheets",
    "scenes",
    "panels",
    "storyboard",
    "images",
    "assembly"
]
