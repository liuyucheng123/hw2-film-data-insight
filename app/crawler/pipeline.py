"""采集管线：列表页 → 详情页 → 幂等入库，并记录每次采集批次。

- 在线模式：限速抓取站点，详情页失败时退化为列表页字段，保证整批不中断；
- 离线模式：从 data/snapshot/films.json 读取快照，断网也能完整演示；
- 每次运行写入 crawl_runs 表，成功/失败都留痕。
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from app.config import DATA_DIR, DB_PATH, DEFAULT_SETTINGS, CrawlSettings
from app.crawler.fetcher import FetchError, FilmFetcher
from app.crawler.parsers import FilmDetail, parse_detail_page, parse_list_page
from app.crawler.store import upsert_films
from app.db import create_db_engine, database_url, init_db, make_session_factory
from app.models import CrawlRun, utc_now

logger = logging.getLogger(__name__)

SNAPSHOT_PATH = DATA_DIR / "snapshot" / "films.json"


@dataclass
class CollectResult:
    pages: int
    films: int
    inserted: int
    updated: int
    status: str


def crawl_live(pages: int, settings: CrawlSettings = DEFAULT_SETTINGS) -> list[FilmDetail]:
    fetcher = FilmFetcher(settings)
    collected: list[FilmDetail] = []

    for page in range(1, pages + 1):
        list_html = fetcher.fetch_list_page(page)
        items = parse_list_page(list_html)
        logger.info("列表页 %s：解析到 %s 条", page, len(items))

        for item in items:
            try:
                detail_html = fetcher.fetch_detail(item.film_id)
                collected.append(parse_detail_page(detail_html, item.film_id))
            except FetchError as exc:
                logger.warning("详情页 %s 抓取失败，退化为列表字段：%s", item.film_id, exc)
                collected.append(FilmDetail(**asdict(item)))

    return collected


def load_snapshot(path: Path = SNAPSHOT_PATH) -> list[FilmDetail]:
    if not path.exists():
        raise FileNotFoundError(f"离线快照不存在：{path}，请先运行 collect 导出快照")
    rows = json.loads(path.read_text(encoding="utf-8"))
    films: list[FilmDetail] = []
    for row in rows:
        release = row.get("release_date")
        if isinstance(release, str) and release:
            row["release_date"] = date.fromisoformat(release)
        else:
            row["release_date"] = None
        films.append(FilmDetail(**row))
    return films


def export_snapshot(
    films: list[FilmDetail] | list[object],
    path: Path = SNAPSHOT_PATH,
) -> int:
    """把领域对象或 ORM 对象导出为离线快照 JSON，返回条数。"""
    rows: list[dict] = []
    for film in films:
        if isinstance(film, FilmDetail):
            row = asdict(film)
        else:
            row = {
                "film_id": film.id,
                "title": film.title,
                "title_en": film.title_en,
                "categories": [item for item in (film.categories or "").split(",") if item],
                "region": film.region,
                "duration_minutes": film.duration_minutes,
                "release_date": film.release_date.isoformat() if film.release_date else None,
                "score": film.score,
                "summary": film.summary,
                "directors": [item for item in (film.directors or "").split(",") if item],
                "actors": [item for item in (film.actors or "").split(",") if item],
                "cover_url": film.cover_url,
                "detail_url": film.detail_url,
            }
        if row.get("release_date") and not isinstance(row["release_date"], str):
            row["release_date"] = row["release_date"].isoformat()
        rows.append(row)

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(rows)


def collect(
    pages: int = 10,
    settings: CrawlSettings = DEFAULT_SETTINGS,
    db_path: Path = DB_PATH,
    *,
    offline: bool = False,
    snapshot_path: Path = SNAPSHOT_PATH,
) -> CollectResult:
    engine = create_db_engine(database_url(db_path))
    init_db(engine)
    session_factory = make_session_factory(engine)

    with session_factory() as session:
        run = CrawlRun(pages=pages)
        session.add(run)
        session.commit()

        try:
            films = load_snapshot(snapshot_path) if offline else crawl_live(pages, settings)
            inserted, updated = upsert_films(session, films)
            run.status = "SUCCESS"
            run.inserted = inserted
            run.updated = updated
            run.finished_at = utc_now()
            session.commit()
            logger.info("采集完成：%s 条，新增 %s，更新 %s", len(films), inserted, updated)
            return CollectResult(
                pages=pages,
                films=len(films),
                inserted=inserted,
                updated=updated,
                status="SUCCESS",
            )
        except Exception as exc:  # noqa: BLE001 - 批次记录需要保留任何失败原因
            run.status = "FAILED"
            run.error = str(exc)
            run.finished_at = utc_now()
            session.commit()
            logger.exception("采集失败")
            raise
