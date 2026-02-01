import pytest
from models import Book, Chapter, Character, Scene, Panel, Page


def test_chapter_instantiation():
    """Test Chapter model instantiation."""
    chapter = Chapter(id="ch1", number=1, title="Test Chapter", content="Content here")
    assert chapter.id == "ch1"
    assert chapter.number == 1
    assert chapter.title == "Test Chapter"
    assert chapter.content == "Content here"


def test_book_instantiation():
    """Test Book model instantiation."""
    chapter = Chapter(id="ch1", number=1, title="Test", content="text")
    book = Book(id="book1", title="Test Book", author="Author", chapters=[chapter])
    assert book.id == "book1"
    assert book.title == "Test Book"
    assert len(book.chapters) == 1
    assert book.chapters[0].id == "ch1"


def test_character_instantiation():
    """Test Character model instantiation."""
    char = Character(
        name="Alice",
        description="Main character",
        visual_description="Tall with brown hair",
        first_appearance_chapter=1
    )
    assert char.name == "Alice"
    assert char.description == "Main character"
    assert char.visual_description == "Tall with brown hair"
    assert char.first_appearance_chapter == 1


def test_scene_instantiation():
    """Test Scene model instantiation."""
    scene = Scene(
        id="s1",
        chapter_id="ch1",
        sequence=1,
        summary="Opening scene",
        location="Library",
        characters_present=["Alice"],
        mood="calm",
        source_text="text"
    )
    assert scene.id == "s1"
    assert scene.chapter_id == "ch1"
    assert scene.characters_present == ["Alice"]
    assert scene.mood == "calm"


def test_panel_instantiation():
    """Test Panel model instantiation and default image_path."""
    panel = Panel(
        id="p1",
        scene_id="s1",
        sequence=1,
        description="Panel desc",
        dialogue=[],
        camera_angle="wide",
        characters=["Alice"],
        action="walking"
    )
    assert panel.id == "p1"
    assert panel.image_path is None
    assert panel.dialogue == []


def test_panel_with_dialogue():
    """Test Panel with dialogue."""
    panel = Panel(
        id="p1",
        scene_id="s1",
        sequence=1,
        description="Panel desc",
        dialogue=[{"character": "Alice", "text": "Hello"}],
        camera_angle="wide",
        characters=["Alice"],
        action="walking"
    )
    assert len(panel.dialogue) == 1
    assert panel.dialogue[0]["character"] == "Alice"
    assert panel.dialogue[0]["text"] == "Hello"


def test_page_instantiation():
    """Test Page model instantiation."""
    page = Page(
        id="page1",
        number=1,
        panel_ids=["p1", "p2"],
        layout_name="grid_2x2",
        image_path=None
    )
    assert page.id == "page1"
    assert page.number == 1
    assert len(page.panel_ids) == 2
    assert page.layout_name == "grid_2x2"
    assert page.image_path is None


def test_model_serialization():
    """Test that models can be serialized to JSON."""
    chapter = Chapter(id="ch1", number=1, title="Test", content="text")
    book = Book(id="book1", title="Test Book", author="Author", chapters=[chapter])
    
    # Pydantic models should serialize to dict
    book_dict = book.model_dump()
    assert book_dict["id"] == "book1"
    assert len(book_dict["chapters"]) == 1
