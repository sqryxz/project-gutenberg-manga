from layouts.base import BaseLayout


class Single(BaseLayout):
    name = "single"
    panel_count = 1
    
    def get_panel_positions(self, page_size: tuple[int, int]) -> list[dict]:
        """Full page with margins."""
        width, height = page_size
        margin = 40
        
        return [{
            "x": margin,
            "y": margin,
            "width": width - 2 * margin,
            "height": height - 2 * margin
        }]
