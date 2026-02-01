from pydantic import BaseModel, field_validator
from typing import Optional


class Character(BaseModel):
    name: str
    description: str
    visual_description: str
    first_appearance_chapter: int
    appears_in_panels: Optional[list[str]] = None  # List of panel IDs where character appears
    
    @field_validator('appears_in_panels', mode='before')
    @classmethod
    def ensure_list(cls, v):
        """Ensure appears_in_panels is always a list, never None."""
        return v if v is not None else []
