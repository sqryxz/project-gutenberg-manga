import pytest
import json
from pathlib import Path
from core.state import PipelineState
from models import Book, Chapter, Character


def test_pipeline_state_instantiation():
    """Test PipelineState instantiation with defaults."""
    state = PipelineState()
    assert state.book is None
    assert state.characters == {}
    assert state.character_refs == {}
    assert state.scenes == []
    assert state.panels == []
    assert state.pages == []
    assert state.current_stage == "ingestion"
    assert state.current_index == 0


def test_pipeline_state_save_load(tmp_path):
    """Test state save and load roundtrip."""
    state = PipelineState()
    state.current_stage = "scenes"
    state.current_index = 5
    
    # Add some data
    chapter = Chapter(id="ch1", number=1, title="Test", content="text")
    book = Book(id="book1", title="Test Book", author="Author", chapters=[chapter])
    state.book = book
    
    char = Character(
        name="Alice",
        description="Main character",
        visual_description="Tall",
        first_appearance_chapter=1
    )
    state.characters["Alice"] = char
    
    # Save
    state_path = tmp_path / "test_state.json"
    state.save(str(state_path))
    
    # Verify file exists
    assert state_path.exists()
    
    # Load
    loaded_state = PipelineState.load(str(state_path))
    
    # Verify fields match
    assert loaded_state.current_stage == "scenes"
    assert loaded_state.current_index == 5
    assert loaded_state.book is not None
    assert loaded_state.book.id == "book1"
    assert "Alice" in loaded_state.characters
    assert loaded_state.characters["Alice"].name == "Alice"


def test_pipeline_state_update_stage():
    """Test update_stage method."""
    state = PipelineState()
    state.update_stage("panels", 10)
    
    assert state.current_stage == "panels"
    assert state.current_index == 10


def test_pipeline_state_json_valid():
    """Test that saved state is valid JSON."""
    state = PipelineState()
    state.current_stage = "test"
    state.current_index = 42
    
    # Save to string
    json_str = state.model_dump_json()
    
    # Should be parseable
    data = json.loads(json_str)
    assert data["current_stage"] == "test"
    assert data["current_index"] == 42
