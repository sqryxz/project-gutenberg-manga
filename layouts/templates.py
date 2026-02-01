from dataclasses import dataclass
from typing import Literal


@dataclass
class PanelPosition:
    x1: float
    y1: float
    x2: float
    y2: float

    def to_pixels(self, page_width: int, page_height: int, gutter: int = 20) -> tuple[int, int, int, int]:
        """Convert percentage coordinates to pixel coordinates.
        
        Args:
            page_width: Total page width in pixels
            page_height: Total page height in pixels
            gutter: Outer margin (default 20, matching user's example)
                    Note: Panel spacing is built into the percentage coordinates
        """
        usable_width = page_width - (2 * gutter)
        usable_height = page_height - (2 * gutter)

        px1 = int(gutter + (self.x1 / 100) * usable_width)
        py1 = int(gutter + (self.y1 / 100) * usable_height)
        px2 = int(gutter + (self.x2 / 100) * usable_width)
        py2 = int(gutter + (self.y2 / 100) * usable_height)

        return (px1, py1, px2, py2)

    def to_dict(self, page_width: int, page_height: int, gutter: int = 20) -> dict:
        """Convert to dictionary format with x, y, width, height for compatibility."""
        px1, py1, px2, py2 = self.to_pixels(page_width, page_height, gutter)
        return {
            "x": px1,
            "y": py1,
            "width": px2 - px1,
            "height": py2 - py1
        }


@dataclass
class LayoutTemplate:
    name: str
    description: str
    panel_count: int
    positions: list[PanelPosition]

    def get_position(self, panel_index: int) -> PanelPosition:
        if panel_index >= len(self.positions):
            return self.positions[-1]
        return self.positions[panel_index]

    def get_panel_positions(self, page_size: tuple[int, int], gutter: int = 20) -> list[dict]:
        """Convert all positions to dictionary format for compatibility with existing code."""
        page_width, page_height = page_size
        return [pos.to_dict(page_width, page_height, gutter) for pos in self.positions]


MANGA_LAYOUTS: dict[str, LayoutTemplate] = {
    "grid_2x2": LayoutTemplate(
        name="grid_2x2",
        description="Classic 2x2 grid for balanced scenes",
        panel_count=4,
        positions=[
            PanelPosition(0, 0, 49, 49),
            PanelPosition(51, 0, 100, 49),
            PanelPosition(0, 51, 49, 100),
            PanelPosition(51, 51, 100, 100),
        ],
    ),
    "grid_3x2": LayoutTemplate(
        name="grid_3x2",
        description="6 panels in a 3×2 grid (dense action)",
        panel_count=6,
        positions=[
            PanelPosition(0, 0, 49, 32),
            PanelPosition(51, 0, 100, 32),
            PanelPosition(0, 34, 49, 66),
            PanelPosition(51, 34, 100, 66),
            PanelPosition(0, 68, 49, 100),
            PanelPosition(51, 68, 100, 100),
        ],
    ),
    "cinematic": LayoutTemplate(
        name="cinematic",
        description="3 panels (1 wide top, 2 bottom) (establishing shots)",
        panel_count=3,
        positions=[
            PanelPosition(0, 0, 100, 40),
            PanelPosition(0, 42, 49, 100),
            PanelPosition(51, 42, 100, 100),
        ],
    ),
    "single": LayoutTemplate(
        name="single",
        description="1 full-page panel (splash pages)",
        panel_count=1,
        positions=[
            PanelPosition(0, 0, 100, 100),
        ],
    ),
    "dynamic": LayoutTemplate(
        name="dynamic",
        description="5 panels (1 large top, 4 smaller bottom) (mixed emphasis)",
        panel_count=5,
        positions=[
            PanelPosition(0, 0, 100, 42),
            PanelPosition(0, 44, 49, 71),
            PanelPosition(51, 44, 100, 71),
            PanelPosition(0, 73, 49, 100),
            PanelPosition(51, 73, 100, 100),
        ],
    ),
    # Additional layouts from the user's example
    "4_grid": LayoutTemplate(
        name="4_grid",
        description="Classic 2x2 grid for balanced scenes",
        panel_count=4,
        positions=[
            PanelPosition(0, 0, 49, 49),
            PanelPosition(51, 0, 100, 49),
            PanelPosition(0, 51, 49, 100),
            PanelPosition(51, 51, 100, 100),
        ],
    ),
    "5_feature_top": LayoutTemplate(
        name="5_feature_top",
        description="Large panel on top, 4 smaller below - good for establishing shots",
        panel_count=5,
        positions=[
            PanelPosition(0, 0, 100, 42),
            PanelPosition(0, 44, 49, 71),
            PanelPosition(51, 44, 100, 71),
            PanelPosition(0, 73, 49, 100),
            PanelPosition(51, 73, 100, 100),
        ],
    ),
    "5_feature_bottom": LayoutTemplate(
        name="5_feature_bottom",
        description="4 panels on top, large panel at bottom - good for dramatic reveals",
        panel_count=5,
        positions=[
            PanelPosition(0, 0, 49, 27),
            PanelPosition(51, 0, 100, 27),
            PanelPosition(0, 29, 49, 56),
            PanelPosition(51, 29, 100, 56),
            PanelPosition(0, 58, 100, 100),
        ],
    ),
    "6_dramatic": LayoutTemplate(
        name="6_dramatic",
        description="6 varied panels for action sequences",
        panel_count=6,
        positions=[
            PanelPosition(0, 0, 58, 32),
            PanelPosition(60, 0, 100, 32),
            PanelPosition(0, 34, 38, 66),
            PanelPosition(40, 34, 100, 66),
            PanelPosition(0, 68, 49, 100),
            PanelPosition(51, 68, 100, 100),
        ],
    ),
    "3_vertical": LayoutTemplate(
        name="3_vertical",
        description="3 stacked horizontal panels",
        panel_count=3,
        positions=[
            PanelPosition(0, 0, 100, 32),
            PanelPosition(0, 34, 100, 66),
            PanelPosition(0, 68, 100, 100),
        ],
    ),
    "2_split": LayoutTemplate(
        name="2_split",
        description="Two large panels split vertically",
        panel_count=2,
        positions=[
            PanelPosition(0, 0, 100, 49),
            PanelPosition(0, 51, 100, 100),
        ],
    ),
}


def get_layout_for_panel_count(panel_count: int) -> LayoutTemplate:
    """Get a layout template based on panel count."""
    if panel_count <= 1:
        return MANGA_LAYOUTS["single"]
    elif panel_count == 2:
        return MANGA_LAYOUTS["2_split"]
    elif panel_count == 3:
        return MANGA_LAYOUTS["3_vertical"]
    elif panel_count == 4:
        return MANGA_LAYOUTS["4_grid"]
    elif panel_count == 5:
        return MANGA_LAYOUTS["5_feature_top"]
    else:
        return MANGA_LAYOUTS["6_dramatic"]


def get_layout_by_name(name: str) -> LayoutTemplate:
    """Get a layout template by name."""
    return MANGA_LAYOUTS.get(name, MANGA_LAYOUTS["5_feature_top"])
