"""统计聚合：把数据库中的影视数据转成看板所需的 JSON 结构。

设计原则：
- 输入是「Film 对象列表」，输出是纯 Python 字典（可 JSON 序列化），不依赖具体 Web 框架；
- 所有比率保留两位小数，避免前端出现 9.500000000001；
- 空数据也有固定结构，前端不需要为 "暂无数据" 写特殊分支。
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from pathlib import Path

import pandas as pd

SCORE_BUCKETS = [0, 6, 7, 8, 9, 10.01]
SCORE_LABELS = ["6 分以下", "6-7 分", "7-8 分", "8-9 分", "9-10 分"]
TOP_N = 10


def _split_csv(value: object) -> list[str]:
    if not isinstance(value, str) or not value.strip():
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _round(value: object) -> float | None:
    if value is None or pd.isna(value):
        return None
    return round(float(value), 2)


def _empty_stats() -> dict:
    return {
        "overview": {
            "total": 0,
            "avg_score": None,
            "avg_duration": None,
            "year_min": None,
            "year_max": None,
            "category_count": 0,
            "region_count": 0,
        },
        "score_distribution": [],
        "category_stats": [],
        "decade_stats": [],
        "region_stats": [],
        "director_stats": [],
        "actor_stats": [],
        "yearly_trend": [],
        "top_films": [],
        "scatter": [],
    }


def films_to_frame(films: Iterable[object]) -> pd.DataFrame:
    """把 ORM 对象或任何带同名属性的对象转成 DataFrame。"""
    records = [
        {
            "id": film.id,
            "title": film.title,
            "categories": getattr(film, "categories", "") or "",
            "region": getattr(film, "region", None),
            "duration_minutes": getattr(film, "duration_minutes", None),
            "release_date": getattr(film, "release_date", None),
            "score": getattr(film, "score", None),
            "directors": getattr(film, "directors", "") or "",
            "actors": getattr(film, "actors", "") or "",
        }
        for film in films
    ]
    frame = pd.DataFrame.from_records(records)
    if frame.empty:
        return frame

    frame["category_list"] = frame["categories"].map(_split_csv)
    frame["director_list"] = frame["directors"].map(_split_csv)
    frame["actor_list"] = frame["actors"].map(_split_csv)
    frame["release_year"] = pd.to_datetime(frame["release_date"], errors="coerce").dt.year
    return frame


def _exploded(frame: pd.DataFrame, column: str) -> pd.DataFrame:
    return frame[[column, "score"]].explode(column).dropna(subset=[column])


def _top_counts(frame: pd.DataFrame, column: str, limit: int = TOP_N) -> list[dict]:
    exploded = _exploded(frame, column)
    if exploded.empty:
        return []
    counts = exploded[column].value_counts().head(limit)
    return [{"name": str(name), "count": int(count)} for name, count in counts.items()]


def _category_stats(frame: pd.DataFrame, limit: int = TOP_N) -> list[dict]:
    exploded = _exploded(frame, "category_list")
    if exploded.empty:
        return []
    grouped = exploded.groupby("category_list", sort=False)
    rows = [
        {
            "name": str(name),
            "count": int(len(group)),
            "avg_score": _round(group["score"].mean()),
        }
        for name, group in grouped
    ]
    rows.sort(key=lambda row: (-row["count"], row["name"]))
    return rows[:limit]


def _score_distribution(frame: pd.DataFrame) -> list[dict]:
    scores = frame["score"].dropna()
    if scores.empty:
        return []
    buckets = pd.cut(scores, bins=SCORE_BUCKETS, labels=SCORE_LABELS, right=False)
    counts = buckets.value_counts().reindex(SCORE_LABELS, fill_value=0)
    return [{"bucket": str(label), "count": int(count)} for label, count in counts.items()]


def _decade_stats(frame: pd.DataFrame) -> list[dict]:
    years = frame["release_year"].dropna()
    if years.empty:
        return []
    decades = (years // 10 * 10).astype(int)
    counts = decades.value_counts().sort_index()
    return [{"decade": int(decade), "count": int(count)} for decade, count in counts.items()]


def _yearly_trend(frame: pd.DataFrame) -> list[dict]:
    subset = frame.dropna(subset=["release_year"])
    if subset.empty:
        return []
    grouped = subset.groupby(subset["release_year"].astype(int))
    rows = [
        {
            "year": int(year),
            "count": int(len(group)),
            "avg_score": _round(group["score"].mean()),
        }
        for year, group in grouped
    ]
    rows.sort(key=lambda row: row["year"])
    return rows


def _top_films(frame: pd.DataFrame, limit: int = TOP_N) -> list[dict]:
    subset = frame.dropna(subset=["score"])
    if subset.empty:
        return []
    top = subset.nlargest(limit, "score")
    return [
        {
            "id": int(row.id),
            "title": str(row.title),
            "score": _round(row.score),
            "year": None if pd.isna(row.release_year) else int(row.release_year),
            "region": None if pd.isna(row.region) else str(row.region),
        }
        for row in top.itertuples()
    ]


def _scatter_points(frame: pd.DataFrame) -> list[dict]:
    subset = frame.dropna(subset=["score", "duration_minutes"])
    return [
        {
            "title": str(row.title),
            "duration": int(row.duration_minutes),
            "score": _round(row.score),
        }
        for row in subset.itertuples()
    ]


def compute_stats(films: Sequence[object] | pd.DataFrame) -> dict:
    """计算看板所需的全部统计指标。"""
    frame = films if isinstance(films, pd.DataFrame) else films_to_frame(films)
    if frame.empty:
        return _empty_stats()

    scores = frame["score"].dropna()
    durations = frame["duration_minutes"].dropna()
    years = frame["release_year"].dropna()
    categories = {name for values in frame["category_list"] for name in values}
    regions = {str(region) for region in frame["region"].dropna() if str(region).strip()}

    overview = {
        "total": int(len(frame)),
        "avg_score": _round(scores.mean()),
        "avg_duration": _round(durations.mean()),
        "year_min": int(years.min()) if not years.empty else None,
        "year_max": int(years.max()) if not years.empty else None,
        "category_count": len(categories),
        "region_count": len(regions),
    }

    return {
        "overview": overview,
        "score_distribution": _score_distribution(frame),
        "category_stats": _category_stats(frame),
        "decade_stats": _decade_stats(frame),
        "region_stats": _top_counts(frame, "region"),
        "director_stats": _top_counts(frame, "director_list"),
        "actor_stats": _top_counts(frame, "actor_list"),
        "yearly_trend": _yearly_trend(frame),
        "top_films": _top_films(frame),
        "scatter": _scatter_points(frame),
    }


def save_stats(stats: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
