from layouts.base import BaseLayout


class Grid2x2(BaseLayout):
    name = "grid_2x2"
    panel_count = 4
    
    def get_panel_positions(self, page_size: tuple[int, int]) -> list[dict]:
        """Return 4 equal quadrants with gutters."""
        width, height = page_size
        gutter = 20
        margin = 40
        
        panel_width = (width - 2 * margin - gutter) // 2
        panel_height = (height - 2 * margin - gutter) // 2
        
        positions = [
            {"x": margin, "y": margin, "width": panel_width, "height": panel_height},
            {"x": margin + panel_width + gutter, "y": margin, "width": panel_width, "height": panel_height},
            {"x": margin, "y": margin + panel_height + gutter, "width": panel_width, "height": panel_height},
            {"x": margin + panel_width + gutter, "y": margin + panel_height + gutter, "width": panel_width, "height": panel_height},
        ]
        return positions
