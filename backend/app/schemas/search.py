"""Pydantic schemas for search results and search history."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SearchResultItem(BaseModel):
    """A single matching chunk returned by the search endpoint."""

    chunk_id: str
    file_name: str
    page: int
    text: str
    score: float


class SearchResponse(BaseModel):
    """Paginated collection of search results."""

    results: list[SearchResultItem]
    total: int
    page: int
    limit: int
    total_pages: int


class SearchHistoryItem(BaseModel):
    """A single recorded search query."""

    model_config = ConfigDict(from_attributes=True)

    query: str
    created_at: datetime
    results_count: int


class SearchSuggestions(BaseModel):
    """Autocomplete suggestions drawn from the user's own search history."""

    items: list[str]
