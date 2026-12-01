"""API 层：路由定义。

接口约定（v1）：
- GET /api/v1/films          列表 + 关键词/类型/地区/评分/年份筛选 + 分页
- GET /api/v1/films/{id}     单条详情
- GET /api/v1/stats          看板所需的全部统计
- GET /api/v1/crawl/runs     最近采集批次
- GET /api/v1/meta           数据源元信息
- GET /health                健康检查（含数据量）
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.analysis.stats import compute_stats
from app.api.deps import get_db
from app.api.schemas import (
    CrawlRunOut,
    FilmListResponse,
    FilmOut,
    HealthOut,
)
from app.config import BASE_URL, DATA_SOURCE, TOTAL_PAGES
from app.models import CrawlRun, Film

DbSession = Annotated[Session, Depends(get_db)]

router = APIRouter()


def _split(value: str | None) -> list[str]:
    if not value:
        return []
    return [item for item in value.split(",") if item]


def to_film_out(film: Film) -> FilmOut:
    return FilmOut(
        id=film.id,
        title=film.title,
        title_en=film.title_en,
        categories=_split(film.categories),
        region=film.region,
        duration_minutes=film.duration_minutes,
        release_date=film.release_date,
        score=film.score,
        summary=film.summary,
        directors=_split(film.directors),
        actors=_split(film.actors),
        cover_url=film.cover_url,
        detail_url=film.detail_url,
    )


@router.get("/health", response_model=HealthOut, tags=["meta"])
def health(session: DbSession) -> HealthOut:
    return HealthOut(
        status="ok",
        films=session.scalar(select(func.count()).select_from(Film)) or 0,
        source=DATA_SOURCE,
    )


@router.get("/api/v1/meta", tags=["meta"])
def meta() -> dict:
    return {
        "source": DATA_SOURCE,
        "base_url": BASE_URL,
        "total_pages": TOTAL_PAGES,
        "docs": "/docs",
    }


@router.get("/api/v1/films", response_model=FilmListResponse, tags=["films"])
def list_films(
    session: DbSession,
    q: str | None = Query(None, max_length=50, description="关键词：中文名/英文名/简介"),
    category: str | None = Query(None, max_length=20, description="类型，精确匹配"),
    region: str | None = Query(None, max_length=50, description="地区，精确匹配"),
    min_score: float | None = Query(None, ge=0, le=10, description="最低评分"),
    year_from: int | None = Query(None, ge=1900, le=2100),
    year_to: int | None = Query(None, ge=1900, le=2100),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> FilmListResponse:
    statement = select(Film)

    if q and q.strip():
        keyword = f"%{q.strip()}%"
        statement = statement.where(
            or_(
                Film.title.like(keyword),
                Film.title_en.like(keyword),
                Film.summary.like(keyword),
            )
        )
    if category:
        statement = statement.where(Film.categories.like(f"%{category}%"))
    if region:
        statement = statement.where(Film.region == region)
    if min_score is not None:
        statement = statement.where(Film.score >= min_score)
    if year_from is not None:
        statement = statement.where(Film.release_date >= date(year_from, 1, 1))
    if year_to is not None:
        statement = statement.where(Film.release_date <= date(year_to, 12, 31))

    total = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    total_pages = max(1, (total + page_size - 1) // page_size)
    rows = session.scalars(
        statement.order_by(Film.score.desc().nullslast(), Film.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return FilmListResponse(
        items=[to_film_out(film) for film in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/api/v1/films/{film_id}", response_model=FilmOut, tags=["films"])
def get_film(film_id: int, session: DbSession) -> FilmOut:
    film = session.get(Film, film_id)
    if film is None:
        raise HTTPException(status_code=404, detail="影视作品不存在")
    return to_film_out(film)


@router.get("/api/v1/stats", tags=["stats"])
def stats(session: DbSession) -> dict:
    films = session.scalars(select(Film).order_by(Film.id.asc())).all()
    return compute_stats(films)


@router.get("/api/v1/crawl/runs", response_model=list[CrawlRunOut], tags=["crawl"])
def crawl_runs(
    session: DbSession,
    limit: int = Query(10, ge=1, le=50),
) -> list[CrawlRunOut]:
    rows = session.scalars(
        select(CrawlRun).order_by(CrawlRun.id.desc()).limit(limit)
    ).all()
    return [CrawlRunOut.model_validate(row) for row in rows]
