"""API 层：请求/响应模型。"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel


class FilmOut(BaseModel):
    id: int
    title: str
    title_en: str | None = None
    categories: list[str] = []
    region: str | None = None
    duration_minutes: int | None = None
    release_date: date | None = None
    score: float | None = None
    summary: str | None = None
    directors: list[str] = []
    actors: list[str] = []
    cover_url: str | None = None
    detail_url: str | None = None


class FilmListResponse(BaseModel):
    items: list[FilmOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class CrawlRunOut(BaseModel):
    id: int
    started_at: datetime
    finished_at: datetime | None = None
    pages: int
    inserted: int
    updated: int
    status: str
    error: str | None = None

    model_config = {"from_attributes": True}


class HealthOut(BaseModel):
    status: str
    films: int
    source: str
