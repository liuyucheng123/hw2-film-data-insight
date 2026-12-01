"""数据库模型：影视作品与采集批次。"""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    """SQLite 不保存时区，统一存 UTC 的 naive datetime。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Film(Base):
    __tablename__ = "films"

    # 直接使用站点 film id 作为主键，保证重复采集幂等
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200), index=True)
    title_en: Mapped[str | None] = mapped_column(String(200), default=None)
    categories: Mapped[str] = mapped_column(String(100), default="")  # 逗号分隔
    region: Mapped[str | None] = mapped_column(String(100), default=None, index=True)
    duration_minutes: Mapped[int | None] = mapped_column(Integer, default=None)
    release_date: Mapped[date | None] = mapped_column(Date, default=None, index=True)
    score: Mapped[float | None] = mapped_column(Float, default=None, index=True)
    summary: Mapped[str | None] = mapped_column(Text, default=None)
    directors: Mapped[str | None] = mapped_column(String(1000), default=None)
    actors: Mapped[str | None] = mapped_column(Text, default=None)
    cover_url: Mapped[str | None] = mapped_column(String(500), default=None)
    detail_url: Mapped[str | None] = mapped_column(String(200), default=None)
    crawled_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)


class CrawlRun(Base):
    __tablename__ = "crawl_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    pages: Mapped[int] = mapped_column(Integer, default=0)
    inserted: Mapped[int] = mapped_column(Integer, default=0)
    updated: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="RUNNING")  # RUNNING/SUCCESS/FAILED
    error: Mapped[str | None] = mapped_column(Text, default=None)
