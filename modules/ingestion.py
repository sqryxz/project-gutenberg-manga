import re
import logging
from pathlib import Path
from models import Book, Chapter

logger = logging.getLogger(__name__)


def clean_gutenberg_headers(text: str) -> str:
    """Remove Project Gutenberg header/footer boilerplate."""
    start_marker = "*** START"
    end_marker = "*** END"
    
    start_idx = text.find(start_marker)
    if start_idx == -1:
        return text
    
    # Find the newline after START marker
    start_idx = text.find("\n", start_idx) + 1
    
    end_idx = text.find(end_marker)
    if end_idx == -1:
        return text[start_idx:]
    
    return text[start_idx:end_idx].strip()


def extract_chapters(text: str) -> list[Chapter]:
    """Extract chapters from text by splitting on CHAPTER markers."""
    # Pattern to match "CHAPTER" or "Chapter" followed by number (Arabic or Roman) and title
    # Also matches "BOOK" divisions
    pattern = r'(?i)^(?:CHAPTER|Chapter|BOOK|Book)\s+([IVXLCDM\d]+)[\s:]*([^\n]*)'
    
    chapters = []
    matches = list(re.finditer(pattern, text, re.MULTILINE))
    
    # If no chapter markers found, treat entire text as single chapter
    if not matches:
        chapter = Chapter(
            id="ch1",
            number=1,
            title="",
            content=text.strip()
        )
        return [chapter]
    
    # Helper to convert Roman numerals to integers
    def roman_to_int(roman: str) -> int:
        roman_map = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100, 'D': 500, 'M': 1000}
        if roman.isdigit():
            return int(roman)
        result = 0
        prev_value = 0
        for char in reversed(roman.upper()):
            value = roman_map.get(char, 0)
            if value < prev_value:
                result -= value
            else:
                result += value
            prev_value = value
        return result
    
    for i, match in enumerate(matches):
        chapter_num_str = match.group(1)
        title = match.group(2).strip()
        start_pos = match.end()
        end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        content = text[start_pos:end_pos].strip()
        
        chapter_num = roman_to_int(chapter_num_str)
        
        chapter = Chapter(
            id=f"ch{chapter_num}",
            number=chapter_num,
            title=title,
            content=content
        )
        chapters.append(chapter)
    
    return chapters


def ingest(file_path: str) -> Book:
    """Read file, clean headers, extract chapters, and return Book object."""
    logger.info(f"Starting ingestion from file: {file_path}")
    path = Path(file_path)
    
    if not path.exists():
        error_msg = f"Input file does not exist: {file_path}"
        logger.error(error_msg)
        raise FileNotFoundError(error_msg)
    
    try:
        logger.debug(f"Reading file: {file_path}")
        raw_text = path.read_text(encoding='utf-8', errors='ignore')
        logger.debug(f"File read successfully, size: {len(raw_text)} characters")
    except Exception as e:
        error_msg = f"Failed to read file {file_path}: {e}"
        logger.error(error_msg)
        raise
    
    try:
        cleaned_text = clean_gutenberg_headers(raw_text)
        logger.debug("Gutenberg headers cleaned")
    except Exception as e:
        logger.warning(f"Error cleaning Gutenberg headers: {e}, continuing with raw text")
        cleaned_text = raw_text
    
    try:
        chapters = extract_chapters(cleaned_text)
        logger.info(f"Extracted {len(chapters)} chapters")
    except Exception as e:
        error_msg = f"Failed to extract chapters: {e}"
        logger.error(error_msg)
        raise
    
    # Infer title and author from first lines if chapters exist
    title = "Unknown Title"
    author = "Unknown Author"
    
    if chapters:
        # Try to extract title from first chapter or first lines
        first_lines = cleaned_text.split('\n')[:10]
        for line in first_lines:
            if line.strip() and len(line.strip()) < 100:
                title = line.strip()
                break
    
    # Generate book ID from filename
    book_id = path.stem.lower().replace(' ', '_')
    logger.debug(f"Generated book ID: {book_id}, title: {title}")
    
    book = Book(
        id=book_id,
        title=title,
        author=author,
        chapters=chapters
    )
    logger.info(f"Ingestion complete: {len(chapters)} chapters extracted")
    return book
