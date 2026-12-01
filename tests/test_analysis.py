from __future__ import annotations

from datetime import date
from types import SimpleNamespace

from app.analysis.stats import compute_stats, films_to_frame, save_stats


def make_film(
    film_id: int,
    title: str,
    score: float | None,
    categories: str,
    region: str | None,
    duration: int | None,
    release: date | None,
    directors: str = "陈凯歌",
    actors: str = "张国荣,张丰毅",
) -> SimpleNamespace:
    return SimpleNamespace(
        id=film_id,
        title=title,
        score=score,
        categories=categories,
        region=region,
        duration_minutes=duration,
        release_date=release,
        directors=directors,
        actors=actors,
    )


def sample_films() -> list[SimpleNamespace]:
    return [
        make_film(1, "霸王别姬", 9.5, "剧情,爱情", "中国内地、中国香港", 171, date(1993, 7, 26)),
        make_film(2, "这个杀手不太冷", 9.5, "剧情,动作,犯罪", "法国", 110, date(1994, 9, 14)),
        make_film(
            3,
            "肖申克的救赎",
            9.5,
            "剧情,犯罪",
            "美国",
            142,
            date(1994, 9, 10),
            directors="弗兰克·德拉邦特",
            actors="蒂姆·罗宾斯",
        ),
        make_film(4, "狮子王", 9.0, "动画,歌舞,冒险", "美国", 89, date(1995, 7, 15)),
        make_film(5, "某部低分片", 5.5, "喜剧", "美国", 95, date(2001, 1, 1)),
    ]


def test_films_to_frame_splits_and_extracts_year() -> None:
    frame = films_to_frame(sample_films())
    assert len(frame) == 5
    assert frame.loc[0, "category_list"] == ["剧情", "爱情"]
    assert frame.loc[0, "release_year"] == 1993


def test_overview_stats() -> None:
    stats = compute_stats(sample_films())
    overview = stats["overview"]
    assert overview["total"] == 5
    assert overview["avg_score"] == 8.6
    assert overview["avg_duration"] == 121.4
    assert overview["year_min"] == 1993
    assert overview["year_max"] == 2001
    assert overview["region_count"] == 3
    assert overview["category_count"] == 8


def test_category_and_people_rankings() -> None:
    stats = compute_stats(sample_films())
    categories = {row["name"]: row for row in stats["category_stats"]}
    assert categories["剧情"]["count"] == 3
    assert categories["剧情"]["avg_score"] == 9.5
    assert stats["director_stats"][0] == {"name": "陈凯歌", "count": 4}
    actors = {row["name"] for row in stats["actor_stats"]}
    assert {"张国荣", "张丰毅", "蒂姆·罗宾斯"} <= actors


def test_score_distribution_and_trend() -> None:
    stats = compute_stats(sample_films())
    distribution = {row["bucket"]: row["count"] for row in stats["score_distribution"]}
    assert distribution["9-10 分"] == 4
    assert distribution["6 分以下"] == 1

    trend = {row["year"]: row["count"] for row in stats["yearly_trend"]}
    assert trend[1994] == 2
    assert stats["decade_stats"] == [
        {"decade": 1990, "count": 4},
        {"decade": 2000, "count": 1},
    ]


def test_top_films_and_scatter() -> None:
    stats = compute_stats(sample_films())
    assert stats["top_films"][0]["title"] == "霸王别姬"
    assert len(stats["scatter"]) == 5


def test_empty_stats_have_stable_shape(tmp_path) -> None:
    stats = compute_stats([])
    assert stats["overview"]["total"] == 0
    assert stats["category_stats"] == []
    assert stats["score_distribution"] == []

    path = tmp_path / "stats.json"
    save_stats(stats, path)
    assert path.exists()
    assert '"total": 0' in path.read_text(encoding="utf-8")
