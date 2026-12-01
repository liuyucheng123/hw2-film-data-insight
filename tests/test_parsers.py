from __future__ import annotations

from datetime import date
from pathlib import Path

from app.crawler.parsers import (
    parse_detail_page,
    parse_list_page,
    parse_region_duration,
    parse_release_date,
    split_title,
)

FIXTURE_DIR = Path(__file__).resolve().parent.parent / "data" / "fixtures"


def read_fixture(name: str) -> str:
    return (FIXTURE_DIR / name).read_text(encoding="utf-8")


def test_split_title() -> None:
    assert split_title("霸王别姬 - Farewell My Concubine") == (
        "霸王别姬",
        "Farewell My Concubine",
    )
    assert split_title("只有中文名") == ("只有中文名", None)


def test_parse_region_duration() -> None:
    assert parse_region_duration("中国内地、中国香港 / 171 分钟") == ("中国内地、中国香港", 171)
    assert parse_region_duration("美国") == ("美国", None)


def test_parse_release_date() -> None:
    assert parse_release_date("1993-07-26 上映") == date(1993, 7, 26)
    assert parse_release_date("未知") is None


def test_parse_list_page_from_fixture() -> None:
    films = parse_list_page(read_fixture("list_page_1.html"))

    assert len(films) == 10
    first = films[0]
    assert first.film_id == 1
    assert first.title == "霸王别姬"
    assert first.title_en == "Farewell My Concubine"
    assert first.categories == ["剧情", "爱情"]
    assert first.region == "中国内地、中国香港"
    assert first.duration_minutes == 171
    assert first.release_date == date(1993, 7, 26)
    assert first.score == 9.5
    assert first.cover_url is not None and first.cover_url.startswith("https://")


def test_parse_list_page_handles_empty_html() -> None:
    assert parse_list_page("") == []


def test_parse_detail_page_from_fixture() -> None:
    film = parse_detail_page(read_fixture("detail_page_1.html"), film_id=1)

    assert film.film_id == 1
    assert film.title == "霸王别姬"
    assert film.categories == ["剧情", "爱情"]
    assert film.score == 9.5
    assert film.release_date == date(1993, 7, 26)
    assert film.duration_minutes == 171
    assert film.summary is not None and "段小楼" in film.summary
    assert "陈凯歌" in film.directors
    assert "张国荣" in film.actors
    assert film.detail_url == "/detail/1"
    assert film.cover_url is not None
