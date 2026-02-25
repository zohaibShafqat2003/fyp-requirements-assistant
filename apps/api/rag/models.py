from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class StoryDocRaw(BaseModel):
    """Directly matches lines in stories.jsonl."""
    id: str
    domain: str
    journey: str
    persona: str
    agent: Optional[str] = None
    kind: Optional[str] = None
    title: str
    body: str
    business_objective: Optional[str] = None
    process_flow: Optional[str] = None
    acceptance_criteria: Optional[List[str]] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)
    source: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class StoryDocIndexed(BaseModel):
    """Row stored in chunks.parquet."""
    id: str
    domain: str
    journey: str
    persona: str
    title: str
    tags: List[str]
    source: Optional[str]
    body: str
    business_objective: Optional[str]
    process_flow: Optional[str]
    acceptance_criteria: Optional[List[str]]
    content_hash: str
    glossary_version: str
    embedding_model: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    policy_flags: Dict[str, Any] = Field(default_factory=dict)


class RagSearchFilters(BaseModel):
    domain: str
    journey: Optional[str] = None
    persona: Optional[str] = None
    tags: Optional[List[str]] = None
    since: Optional[datetime] = None
    until: Optional[datetime] = None


class RagSearchRequest(BaseModel):
    query: str
    k: int = 10
    filters: RagSearchFilters
    mmr: Optional[bool] = False


class RagHit(BaseModel):
    id: str
    title: str
    score: float
    domain: str
    journey: str
    persona: str
    tags: List[str]
    source: Optional[str]
    snippet: str
    normalized_terms_used: List[str]
    glossary_version: str
    embedding_model: str
    content_hash: str
    updated_at: Optional[datetime] = None


class RagSearchResponse(BaseModel):
    hits: List[RagHit]
    corpus_version: str
    index_type: str
    index_params: Dict[str, Any]
