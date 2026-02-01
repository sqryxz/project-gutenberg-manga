from layouts.base import BaseLayout


class Dynamic(BaseLayout):
    name = "dynamic"
    panel_count = 5
    
    def get_panel_positions(self, page_size: tuple[int, int]) -> list[dict]:
        """Mixed sizes: 1 large top, 4 smaller bottom."""
        width, height = page_size
        gutter = 20
        margin = 40
        
        # Calculate bottom panel height first (use minimal space for bottom grid)
        # Then top panel takes all remaining space
        available_height = height - 2 * margin
        # Bottom grid uses minimal space (25% of available height) so top panel gets maximum space
        bottom_grid_height = int(available_height * 0.25)
        bottom_panel_height = (bottom_grid_height - gutter) // 2  # 2 rows with gutter between
        
        # Top panel takes all remaining space
        top_height = available_height - bottom_grid_height - gutter
        top_panel = {
            "x": margin,
            "y": margin,
            "width": width - 2 * margin,
            "height": top_height
        }
        
        # Bottom 4 panels in 2x2 grid
        bottom_panel_width = (width - 2 * margin - gutter) // 2
        bottom_y = margin + top_height + gutter
        
        positions = [top_panel]
        for row in range(2):
            for col in range(2):
                positions.append({
                    "x": margin + col * (bottom_panel_width + gutter),
                    "y": bottom_y + row * (bottom_panel_height + gutter),
                    "width": bottom_panel_width,
                    "height": bottom_panel_height
                })
        return positions
