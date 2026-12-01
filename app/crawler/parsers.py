"""HTML 解析层：把列表页与详情页转换成领域对象。

站点为服务端渲染（SSR）版本，页面结构稳定，使用 CSS 选择器提取：
- 列表页：`div.el-card.item` 卡片，`a.name h2` 为标题，`div.categories button span` 为类型，
  `div.info` 中依次是「地区 / 时长」与「上映日期」，`p.score` 为评分；
- 详情页：额外包含 `div.drama` 剧情简介、`div.directors` 导演、`div.actors p.name` 演员。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

from bs4 import BeautifulSoup

_DURATION_PATTERN = re.compile(r"(\d+)\s*分钟")
_DATE_PATTERN = re.compile(r"(\d{4}-\d{2}-\d{2})")


@dataclass
class FilmListItem:
    film_id: int
    title: str
    title_en: str | None = None
    categories: list[str] = field(default_factory=list)
    region: str | None = None
    duration_minutes: int | None = None
    release_date: date | None = None
    score: float | None = None
    cover_url: str | None = None


@dataclass
class FilmDetail(FilmListItem):
    summary: str | None = None
    directors: list[str] = field(default_factory=list)
    actors: list[str] = field(default_factory=list)
    detail_url: str | None = None


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def split_title(raw: str) -> tuple[str, str | None]:
    """把「霸王别姬 - Farewell My Concubine」拆成中文名与英文名。"""
    text = raw.strip()
    if " - " in text:
        chinese, english = text.split(" - ", 1)
        return chinese.strip(), english.strip() or None
    return text, None


def parse_region_duration(text: str) -> tuple[str | None, int | None]:
    region, _, duration_text = text.partition("/")
    duration_match = _DURATION_PATTERN.search(duration_text)
    return (region.strip() or None), (int(duration_match.group(1)) if duration_match else None)


def parse_release_date(text: str) -> date | None:
    match = _DATE_PATTERN.search(text)
    if not match:
        return None
    try:
        return datetime.strptime(match.group(1), "%Y-%m-%d").date()
    except ValueError:
        return None


def parse_score(element) -> float | None:
    if element is None:
        return None
    text = element.get_text(strip=True)
    try:
        return float(text)
    except ValueError:
        return None


def _parse_categories(card) -> list[str]:
    return [item.get_text(strip=True) for item in card.select("div.categories button span")]


def _parse_infos(card) -> tuple[str | None, int | None, date | None]:
    infos = [item.get_text(" ", strip=True) for item in card.select("div.info")]
    region, duration = parse_region_duration(infos[0]) if infos else (None, None)
    release = parse_release_date(infos[1]) if len(infos) > 1 else None
    return region, duration, release


def parse_list_page(html: str) -> list[FilmListItem]:
    soup = _soup(html)
    films: list[FilmListItem] = []

    for card in soup.select("div.el-card.item"):
        link = card.select_one("a.name")
        if link is None or not link.get("href"):
            continue
        href = str(link.get("href"))
        try:
            film_id = int(href.rstrip("/").rsplit("/", 1)[-1])
        except ValueError:
            continue

        heading = link.select_one("h2")
        title, title_en = split_title(heading.get_text(strip=True) if heading else "")
        region, duration, release = _parse_infos(card)
        cover = card.select_one("img.cover")

        films.append(
            FilmListItem(
                film_id=film_id,
                title=title,
                title_en=title_en,
                categories=_parse_categories(card),
                region=region,
                duration_minutes=duration,
                release_date=release,
                score=parse_score(card.select_one("p.score")),
                cover_url=str(cover.get("src")) if cover and cover.get("src") else None,
            )
        )

    return films


def parse_detail_page(html: str, film_id: int) -> FilmDetail:
    soup = _soup(html)

    heading = soup.select_one("h2")
    title, title_en = split_title(heading.get_text(strip=True) if heading else "")

    info_section = soup.select("div.info")
    infos = [item.get_text(" ", strip=True) for item in info_section]
    region, duration = parse_region_duration(infos[0]) if infos else (None, None)
    release = parse_release_date(infos[1]) if len(infos) > 1 else None

    drama = soup.select_one("div.drama")
    cover = soup.select_one("img.cover")

    directors = [
        item.get_text(strip=True)
        for item in soup.select("div.directors p.name")
        if item.get_text(strip=True)
    ]
    actors = [
        item.get_text(strip=True)
        for item in soup.select("div.actors p.name")
        if item.get_text(strip=True)
    ]

    return FilmDetail(
        film_id=film_id,
        title=title,
        title_en=title_en,
        categories=_parse_categories(soup),
        region=region,
        duration_minutes=duration,
        release_date=release,
        score=parse_score(soup.select_one("p.score")),
        cover_url=str(cover.get("src")) if cover and cover.get("src") else None,
        summary=drama.get_text(" ", strip=True) if drama else None,
        directors=directors,
        actors=actors,
        detail_url=f"/detail/{film_id}",
    )
