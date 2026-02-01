import re
from pydantic import BaseModel


class Scene(BaseModel):
    id: str
    chapter_id: str
    sequence: int
    summary: str
    location: str
    characters_present: list[str]
    mood: str
    source_text: str
    
    def word_count(self) -> int:
        """Count words in the scene's source text."""
        if not self.source_text:
            return 0
        # Split on whitespace and filter out empty strings
        words = self.source_text.split()
        return len(words)
    
    def extract_dialogue(self) -> list[str]:
        """Extract dialogue lines from source text.
        
        Looks for text within quotation marks (single or double).
        Returns a list of dialogue strings.
        """
        if not self.source_text:
            return []
        
        # Match text within quotes (handles both single and double quotes)
        # This regex matches: "text" or 'text' or "text with 'nested' quotes"
        dialogue_pattern = r'["\']([^"\']*(?:"[^"]*"|\'[^\']*\')*[^"\']*)["\']'
        matches = re.findall(dialogue_pattern, self.source_text)
        
        # Also try to match common dialogue patterns like:
        # "Text," he said.
        # "Text!" she exclaimed.
        # This is a simple extraction - may need refinement based on actual text format
        return matches if matches else []
