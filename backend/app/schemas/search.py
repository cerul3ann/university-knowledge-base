from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SearchResultItem(BaseModel):
    chunk_id: str
    file_name: str
    page: int
    text: str
    score: float


class SearchResponse(BaseModel):
    results: list[SearchResultItem]
    total: int
    page: int
    limit: int
    total_pages: int


class SearchHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    query: str
    created_at: datetime
    results_count: int


class SearchSuggestions(BaseModel):
    items: list[str]
