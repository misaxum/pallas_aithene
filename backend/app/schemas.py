from typing import Literal

from pydantic import BaseModel, Field

SearchMode = Literal["fulltext", "semantic", "hybrid", "metadata"]


class SearchRequest(BaseModel):
    mode: SearchMode = "fulltext"
    query: str = ""
    filters: dict[str, list[str]] = Field(default_factory=dict)
    date_from: str | None = None
    date_to: str | None = None
    page: int = 1
    pagesize: int = 20


class FacetsRequest(BaseModel):
    filters: dict[str, list[str]] = Field(default_factory=dict)
    date_from: str | None = None
    date_to: str | None = None


class Hit(BaseModel):
    id: str
    url: str
    title: str
    description: str = ""
    snippet: str | None = None
    art: str = ""
    status_code: str = ""
    zitation: str = ""
    datum: str | None = None
    fraktionen: list[str] = Field(default_factory=list)
    score: float | None = None


class FacetBucket(BaseModel):
    key: str
    doc_count: int


class FacetGroup(BaseModel):
    field: str
    label: str
    buckets: list[FacetBucket]
    complete: bool = True
    primary: bool = False


class SearchResponse(BaseModel):
    mode: SearchMode
    total: int
    page: int
    pagesize: int
    took_ms: int
    hits: list[Hit]


class FacetsResponse(BaseModel):
    total: int
    facets: list[FacetGroup]
    facets_complete: bool


class SuggestItem(BaseModel):
    id: str
    title: str
    url: str
    art: str = ""
    zitation: str = ""
    datum: str | None = None


class SuggestResponse(BaseModel):
    items: list[SuggestItem]
