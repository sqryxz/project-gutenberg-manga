from pydantic import BaseModel
from typing import Optional


class Page(BaseModel):
    id: str
    number: int
    panel_ids: list[str]
    layout_name: str
    image_path: Optional[str] = None
