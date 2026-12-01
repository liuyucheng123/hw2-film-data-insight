"""入库：把解析结果以幂等方式写入 SQLite。

幂等策略：以站点 film id 为主键，先查后改；重复采集只会更新，不会产生重复行。
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy.orm import Session

from app.crawler.parsers import FilmDetail
from app.models import Film

_STRING_FIELDS = ("categories", "directors", "actors")


def film_to_row(film: FilmDetail) -> dict:
    """把领域对象转成数据库行；列表字段用逗号连接，便于 SQLite 存储与简单检索。"""
    return {
        "id": film.film_id,
        "title": film.title,
        "title_en": film.title_en,
        "categories": ",".join(film.categories),
        "region": film.region,
        "duration_minutes": film.duration_minutes,
        "release_date": film.release_date,
        "score": film.score,
        "summary": film.summary,
        "directors": ",".join(film.directors),
        "actors": ",".join(film.actors),
        "cover_url": film.cover_url,
        "detail_url": film.detail_url,
    }


def upsert_films(session: Session, films: Iterable[FilmDetail]) -> tuple[int, int]:
    """写入或更新影视数据，返回（新增数，更新数）。"""
    inserted = 0
    updated = 0
    for film in films:
        values = film_to_row(film)
        existing = session.get(Film, film.film_id)
        if existing is None:
            session.add(Film(**values))
            inserted += 1
        else:
            for key, value in values.items():
                setattr(existing, key, value)
            updated += 1
    session.commit()
    return inserted, updated
