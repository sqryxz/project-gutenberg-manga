from abc import ABC, abstractmethod
from layouts.templates import LayoutTemplate
from config.layouts import MARGIN_SIZE


class BaseLayout(ABC):
    name: str
    panel_count: int
    
    @abstractmethod
    def get_panel_positions(self, page_size: tuple[int, int]) -> list[dict]:
        """Return list of panel positions with x, y, width, height."""
        pass


class TemplateLayoutAdapter(BaseLayout):
    """Adapter to make LayoutTemplate work with BaseLayout interface."""
    
    def __init__(self, template: LayoutTemplate):
        self.template = template
        self.name = template.name
        self.panel_count = template.panel_count
    
    def get_panel_positions(self, page_size: tuple[int, int]) -> list[dict]:
        """Return list of panel positions with x, y, width, height.
        
        Uses MARGIN_SIZE (40) as gutter to match old layout system's margin behavior.
        """
        return self.template.get_panel_positions(page_size, gutter=MARGIN_SIZE)
