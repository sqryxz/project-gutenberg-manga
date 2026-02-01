from pydantic import BaseModel


class Chapter(BaseModel):
    id: str
    number: int
    title: str
    content: str


class Book(BaseModel):
    id: str
    title: str
    author: str
    chapters: list[Chapter]
