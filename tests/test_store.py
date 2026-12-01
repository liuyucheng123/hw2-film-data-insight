from __future__ import annotations

from datetime import date

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.crawler.parsers import FilmDetail
from app.crawler.store import film_to_row, upsert_films
from app.models import Base, Film


def make_film(title: str = "霸王别姬", score: float = 9.5) -> FilmDetail:
    return FilmDetail(
        film_id=1,
        title=title,
        title_en="Farewell My Concubine",
        categories=["剧情", "爱情"],
        region="中国内地、中国香港",
        duration_minutes=171,
        release_date=date(1993, 7, 26),
        score=score,
        cover_url="https://example.com/cover.jpg",
        summary="影片简介",
        directors=["陈凯歌"],
        actors=["张国荣", "张丰毅"],
        detail_url="/detail/1",
    )


def make_session():
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def test_film_to_row_joins_list_fields() -> None:
    row = film_to_row(make_film())
    assert row["categories"] == "剧情,爱情"
    assert row["directors"] == "陈凯歌"
    assert row["actors"] == "张国荣,张丰毅"


def test_upsert_inserts_then_updates_without_duplicates() -> None:
    session = make_session()

    inserted, updated = upsert_films(session, [make_film()])
    assert (inserted, updated) == (1, 0)

    inserted, updated = upsert_films(session, [make_film(title="霸王别姬（修复版）", score=9.6)])
    assert (inserted, updated) == (0, 1)

    films = session.query(Film).all()
    assert len(films) == 1
    assert films[0].title == "霸王别姬（修复版）"
    assert films[0].score == 9.6
    session.close()


def test_upsert_multiple_films_counts() -> None:
    session = make_session()
    other = make_film()
    other.film_id = 2
    other.title = "这个杀手不太冷"

    inserted, updated = upsert_films(session, [make_film(), other])
    assert (inserted, updated) == (2, 0)

    inserted, updated = upsert_films(session, [make_film(), other])
    assert (inserted, updated) == (0, 2)
    session.close()
