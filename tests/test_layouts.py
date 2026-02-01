import pytest
from layouts import get_layout, LAYOUTS
from layouts.grid_2x2 import Grid2x2
from layouts.grid_3x2 import Grid3x2
from layouts.cinematic import Cinematic
from layouts.single import Single
from layouts.dynamic import Dynamic


def test_base_layout_cannot_instantiate():
    """Test that BaseLayout cannot be instantiated directly."""
    from layouts.base import BaseLayout
    with pytest.raises(TypeError):
        BaseLayout()


def test_grid_2x2_layout():
    """Test Grid2x2 layout."""
    layout = Grid2x2()
    assert layout.name == "grid_2x2"
    assert layout.panel_count == 4
    
    positions = layout.get_panel_positions((2480, 3508))
    assert len(positions) == 4
    
    # Check no overlaps
    for i, pos1 in enumerate(positions):
        for j, pos2 in enumerate(positions):
            if i != j:
                # Check if rectangles overlap
                overlap = not (
                    pos1["x"] + pos1["width"] <= pos2["x"] or
                    pos2["x"] + pos2["width"] <= pos1["x"] or
                    pos1["y"] + pos1["height"] <= pos2["y"] or
                    pos2["y"] + pos2["height"] <= pos1["y"]
                )
                assert not overlap, f"Panels {i} and {j} overlap"
    
    # Check all within page bounds
    for pos in positions:
        assert pos["x"] >= 0
        assert pos["y"] >= 0
        assert pos["x"] + pos["width"] <= 2480
        assert pos["y"] + pos["height"] <= 3508


def test_grid_3x2_layout():
    """Test Grid3x2 layout."""
    layout = Grid3x2()
    assert layout.panel_count == 6
    
    positions = layout.get_panel_positions((2480, 3508))
    assert len(positions) == 6
    
    # Check no overlaps
    for i, pos1 in enumerate(positions):
        for j, pos2 in enumerate(positions):
            if i != j:
                overlap = not (
                    pos1["x"] + pos1["width"] <= pos2["x"] or
                    pos2["x"] + pos2["width"] <= pos1["x"] or
                    pos1["y"] + pos1["height"] <= pos2["y"] or
                    pos2["y"] + pos2["height"] <= pos1["y"]
                )
                assert not overlap


def test_cinematic_layout():
    """Test Cinematic layout."""
    layout = Cinematic()
    assert layout.panel_count == 3
    
    positions = layout.get_panel_positions((2480, 3508))
    assert len(positions) == 3
    
    # Top panel should be wide
    assert positions[0]["width"] > positions[1]["width"]


def test_single_layout():
    """Test Single layout."""
    layout = Single()
    assert layout.panel_count == 1
    
    positions = layout.get_panel_positions((2480, 3508))
    assert len(positions) == 1
    assert positions[0]["width"] > 2000  # Should cover most of page


def test_dynamic_layout():
    """Test Dynamic layout."""
    layout = Dynamic()
    assert layout.panel_count == 5
    
    positions = layout.get_panel_positions((2480, 3508))
    assert len(positions) == 5


def test_get_layout_factory():
    """Test layout factory function."""
    layout = get_layout("grid_2x2")
    assert isinstance(layout, Grid2x2)
    
    layout = get_layout("grid_3x2")
    assert isinstance(layout, Grid3x2)
    
    layout = get_layout("cinematic")
    assert isinstance(layout, Cinematic)
    
    layout = get_layout("single")
    assert isinstance(layout, Single)
    
    layout = get_layout("dynamic")
    assert isinstance(layout, Dynamic)
    
    with pytest.raises(ValueError):
        get_layout("nonexistent")


def test_all_layouts_in_registry():
    """Test that all layouts are in registry."""
    assert "grid_2x2" in LAYOUTS
    assert "grid_3x2" in LAYOUTS
    assert "cinematic" in LAYOUTS
    assert "single" in LAYOUTS
    assert "dynamic" in LAYOUTS
