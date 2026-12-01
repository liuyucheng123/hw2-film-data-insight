from __future__ import annotations

from pathlib import Path

import pytest
import requests

from app.config import CrawlSettings
from app.crawler.fetcher import FetchError, FilmFetcher

FIXTURE_DIR = Path(__file__).resolve().parent.parent / "data" / "fixtures"


def make_settings(tmp_path: Path, **overrides) -> CrawlSettings:
    values = {
        "request_interval": 0,
        "timeout": 1,
        "max_retries": 3,
        "backoff_base": 0,
        "cache_dir": tmp_path,
        "use_cache": True,
    }
    values.update(overrides)
    return CrawlSettings(**values)


class StubSession(requests.Session):
    """不访问网络的假会话：记录调用次数，按需抛错或返回固定响应。"""

    def __init__(self, response_text: str = "<html>ok</html>", fail_times: int = 0):
        super().__init__()
        self.response_text = response_text
        self.fail_times = fail_times
        self.calls = 0

    def get(self, url, **kwargs):  # type: ignore[override]
        self.calls += 1
        if self.calls <= self.fail_times:
            raise requests.ConnectionError("boom")
        response = requests.Response()
        response.status_code = 200
        response._content = self.response_text.encode("utf-8")
        response.headers["Content-Type"] = "text/html; charset=utf-8"
        response.url = url
        return response


def test_cache_path_is_stable_and_url_specific(tmp_path: Path) -> None:
    fetcher = FilmFetcher(make_settings(tmp_path))
    first = fetcher.cache_path("https://example.com/a")
    second = fetcher.cache_path("https://example.com/a")
    other = fetcher.cache_path("https://example.com/b")
    assert first == second
    assert first != other
    assert first.suffix == ".html"


def test_fetch_writes_and_reuses_cache(tmp_path: Path) -> None:
    session = StubSession("<html>cached</html>")
    fetcher = FilmFetcher(make_settings(tmp_path), session=session)

    text = fetcher.fetch("https://example.com/page")
    assert text == "<html>cached</html>"
    assert session.calls == 1

    # 第二次应直接命中缓存，不再请求
    assert fetcher.fetch("https://example.com/page") == "<html>cached</html>"
    assert session.calls == 1


def test_fetch_retries_then_succeeds(tmp_path: Path) -> None:
    session = StubSession("retry-ok", fail_times=2)
    fetcher = FilmFetcher(make_settings(tmp_path, max_retries=3), session=session)
    fetcher._sleep = lambda _: None  # 测试中不真的等待

    assert fetcher.fetch("https://example.com/retry") == "retry-ok"
    assert session.calls == 3


def test_fetch_raises_after_retries_exhausted(tmp_path: Path) -> None:
    session = StubSession(fail_times=99)
    fetcher = FilmFetcher(make_settings(tmp_path, max_retries=2), session=session)
    fetcher._sleep = lambda _: None

    with pytest.raises(FetchError):
        fetcher.fetch("https://example.com/fail")
    assert session.calls == 2


def test_list_and_detail_urls(tmp_path: Path) -> None:
    fetcher = FilmFetcher(make_settings(tmp_path), session=StubSession())
    seen: list[str] = []
    fetcher.fetch = lambda url: seen.append(url) or url  # type: ignore[method-assign]

    assert fetcher.fetch_list_page(3).endswith("/page/3")
    assert fetcher.fetch_detail(7).endswith("/detail/7")
    assert seen == [
        "https://ssr1.scrape.center/page/3",
        "https://ssr1.scrape.center/detail/7",
    ]
