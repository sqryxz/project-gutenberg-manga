from layouts.base import BaseLayout


class Grid3x2(BaseLayout):
    name = "grid_3x2"
    panel_count = 6
    
    def get_panel_positions(self, page_size: tuple[int, int]) -> list[dict]:
        """Return 3 rows × 2 columns."""
        width, height = page_size
        gutter = 20
        margin = 40
        
        panel_width = (width - 2 * margin - gutter) // 2
        panel_height = (height - 2 * margin - 2 * gutter) // 3
        
        positions = []
        for row in range(3):
            for col in range(2):
                positions.append({
                    "x": margin + col * (panel_width + gutter),
                    "y": margin + row * (panel_height + gutter),
                    "width": panel_width,
                    "height": panel_height
                })
        return positions
