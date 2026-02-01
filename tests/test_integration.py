import pytest
from pathlib import Path
from modules.ingestion import ingest
from models import Book


def test_ingestion_with_fixture():
    """Test ingestion with sample fixture."""
    fixture_path = Path(__file__).parent / "fixtures" / "sample_chapter.txt"
    book = ingest(str(fixture_path))
    
    assert book is not None
    assert len(book.chapters) == 2
    assert book.chapters[0].title == "The Beginning"
    assert book.chapters[1].title == "The Discovery"
    
    # Verify content
    assert "Alice" in book.chapters[0].content
    assert "library" in book.chapters[0].content
    assert "book" in book.chapters[1].content


def test_book_structure():
    """Test that ingested book has correct structure."""
    fixture_path = Path(__file__).parent / "fixtures" / "sample_chapter.txt"
    book = ingest(str(fixture_path))
    
    # Book should have metadata
    assert book.id is not None
    assert book.title is not None
    assert book.author is not None
    
    # Chapters should have all required fields
    for chapter in book.chapters:
        assert chapter.id is not None
        assert chapter.number > 0
        assert chapter.content is not None
