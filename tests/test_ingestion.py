import pytest
from pathlib import Path
from modules.ingestion import clean_gutenberg_headers, extract_chapters, ingest


def test_clean_gutenberg_headers():
    """Test cleaning Gutenberg headers."""
    text = """Header text
*** START OF THE PROJECT GUTENBERG EBOOK ***
Chapter 1
Content here
*** END OF THE PROJECT GUTENBERG EBOOK ***
Footer"""
    
    cleaned = clean_gutenberg_headers(text)
    assert "Header text" not in cleaned
    assert "Footer" not in cleaned
    assert "Chapter 1" in cleaned
    assert "Content here" in cleaned


def test_clean_gutenberg_headers_no_markers():
    """Test cleaning when no markers present."""
    text = "Just regular text"
    cleaned = clean_gutenberg_headers(text)
    assert cleaned == text


def test_extract_chapters():
    """Test chapter extraction."""
    text = """CHAPTER 1: The Beginning
This is chapter 1 content.

CHAPTER 2: The Middle
This is chapter 2 content."""
    
    chapters = extract_chapters(text)
    assert len(chapters) == 2
    assert chapters[0].number == 1
    assert chapters[0].title == "The Beginning"
    assert chapters[1].number == 2
    assert chapters[1].title == "The Middle"


def test_extract_chapters_no_markers():
    """Test extraction when no chapter markers."""
    text = "Just some text without chapters"
    chapters = extract_chapters(text)
    assert len(chapters) == 1
    assert chapters[0].number == 1
    assert chapters[0].content == text.strip()


def test_extract_chapters_roman_numerals():
    """Test extraction with Roman numerals."""
    text = """CHAPTER I: First
Content one.

CHAPTER II: Second
Content two."""
    
    chapters = extract_chapters(text)
    assert len(chapters) == 2
    assert chapters[0].number == 1
    assert chapters[1].number == 2


def test_ingest_function(tmp_path):
    """Test ingest function with sample file."""
    test_file = tmp_path / "test_book.txt"
    test_file.write_text("""*** START OF THE PROJECT GUTENBERG EBOOK ***

Test Book Title
By Test Author

CHAPTER 1: The Beginning
This is the first chapter content.

CHAPTER 2: The Middle
This is the second chapter content.

*** END OF THE PROJECT GUTENBERG EBOOK ***""")
    
    book = ingest(str(test_file))
    assert book is not None
    assert len(book.chapters) == 2
    assert book.chapters[0].title == "The Beginning"
    assert book.chapters[1].title == "The Middle"
