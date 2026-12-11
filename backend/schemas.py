from pydantic import BaseModel

class ArticleOut(BaseModel):
    id: int
    title: str
    authors: str | None = None
    journal_title: str | None = None
    doi: str | None = None
    url: str | None = None
    publication_year: int | None = None
    source: str
    category: str | None = None
    class Config:
        from_attributes = True
