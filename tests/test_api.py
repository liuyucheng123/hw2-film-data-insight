from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_db
from app.crawler.parsers import FilmDetail
from app.crawler.store import upsert_films
from app.db import create_db_engine, init_db, make_session_factory
from app.main import app


def make_film(film_id: int, title: str, score: float, categories: list[str], region: str) -> FilmDetail:
    return FilmDetail(
        film_id=film_id,
        title=title,
        title_en=f"{title} EN",
        categories=categories,
        region=region,
        duration_minutes=120 + film_id,
        release_date=date(1990 + film_id, 1, 1),
        score=score,
        cover_url=None,
        summary=f"{title} 的剧情简介",
        directors=["导演甲"],
        actors=["演员甲", "演员乙"],
        detail_url=f"/detail/{film_id}",
    )


@pytest.fixture()
def client(tmp_path: Path):
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    init_db(engine)
    session_factory = make_session_factory(engine)
    with session_factory() as session:
        upsert_films(
            session,
            [
                make_film(1, "霸王别姬", 9.5, ["剧情", "爱情"], "中国"),
                make_film(2, "狮子王", 9.0, ["动画", "冒险"], "美国"),
                make_film(3, "某部片子", 7.5, ["剧情"], "美国"),
            ],
        )

    def override_get_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["films"] == 3


def test_list_films_pagination_and_order(client: TestClient) -> None:
    response = client.get("/api/v1/films", params={"page_size": 2})
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 3
    assert payload["total_pages"] == 2
    assert len(payload["items"]) == 2
    assert payload["items"][0]["title"] == "霸王别姬"  # 按评分降序

    second = client.get("/api/v1/films", params={"page_size": 2, "page": 2}).json()
    assert len(second["items"]) == 1


def test_filters(client: TestClient) -> None:
    by_keyword = client.get("/api/v1/films", params={"q": "狮子"}).json()
    assert by_keyword["total"] == 1

    by_category = client.get("/api/v1/films", params={"category": "剧情"}).json()
    assert by_category["total"] == 2

    by_region = client.get("/api/v1/films", params={"region": "美国"}).json()
    assert by_region["total"] == 2

    by_score = client.get("/api/v1/films", params={"min_score": 9}).json()
    assert by_score["total"] == 2

    by_year = client.get("/api/v1/films", params={"year_from": 1994}).json()
    assert by_year["total"] == 0


def test_film_detail_and_404(client: TestClient) -> None:
    response = client.get("/api/v1/films/1")
    assert response.status_code == 200
    film = response.json()
    assert film["title"] == "霸王别姬"
    assert film["categories"] == ["剧情", "爱情"]
    assert film["directors"] == ["导演甲"]

    missing = client.get("/api/v1/films/999")
    assert missing.status_code == 404


def test_stats_shape(client: TestClient) -> None:
    payload = client.get("/api/v1/stats").json()
    assert payload["overview"]["total"] == 3
    assert payload["overview"]["avg_score"] == 8.67
    assert len(payload["score_distribution"]) == 5
    assert payload["top_films"][0]["title"] == "霸王别姬"
    assert {row["name"] for row in payload["category_stats"]} == {"剧情", "爱情", "动画", "冒险"}


def test_crawl_runs_empty(client: TestClient) -> None:
    response = client.get("/api/v1/crawl/runs")
    assert response.status_code == 200
    assert response.json() == []


def test_meta_and_index(client: TestClient) -> None:
    meta = client.get("/api/v1/meta").json()
    assert meta["source"]
    assert meta["docs"] == "/docs"

    index = client.get("/")
    assert index.status_code == 200
    assert "影视作品数据看板" in index.text
