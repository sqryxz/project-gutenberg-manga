from layouts.base import BaseLayout


class Cinematic(BaseLayout):
    name = "cinematic"
    panel_count = 3
    
    def get_panel_positions(self, page_size: tuple[int, int]) -> list[dict]:
        """One wide panel top (full width, 40% height), two panels bottom (50% width each, 55% height)."""
        width, height = page_size
        gutter = 20
        margin = 40
        
        # Top wide panel
        top_panel = {
            "x": margin,
            "y": margin,
            "width": width - 2 * margin,
            "height": int((height - 2 * margin - gutter) * 0.4)
        }
        
        # Bottom two panels
        bottom_panel_width = (width - 2 * margin - gutter) // 2
        bottom_panel_height = int((height - 2 * margin - gutter) * 0.55)
        bottom_y = margin + top_panel["height"] + gutter
        
        positions = [
            top_panel,
            {
                "x": margin,
                "y": bottom_y,
                "width": bottom_panel_width,
                "height": bottom_panel_height
            },
            {
                "x": margin + bottom_panel_width + gutter,
                "y": bottom_y,
                "width": bottom_panel_width,
                "height": bottom_panel_height
            }
        ]
        return positions
