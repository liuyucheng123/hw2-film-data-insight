"""请求层：会话复用、礼貌限速、失败重试与本地缓存。

设计要点：
- 限速用 monotonic 时钟，避免系统时间调整影响；
- 缓存以 URL 的 sha256 命名，重复运行不会重复请求，方便演示与排错；
- 站点响应头已声明 utf-8；若缺少 charset，则按 utf-8 解码，避免中文乱码。
"""

from __future__ import annotations

import hashlib
import logging
import time
from pathlib import Path

import requests

from app.config import DEFAULT_SETTINGS, CrawlSettings

logger = logging.getLogger(__name__)


class FetchError(RuntimeError):
    """多次重试后仍无法获取页面。"""


class FilmFetcher:
    def __init__(
        self,
        settings: CrawlSettings = DEFAULT_SETTINGS,
        session: requests.Session | None = None,
    ) -> None:
        self.settings = settings
        self.session = session or requests.Session()
        self.session.headers.setdefault("User-Agent", settings.user_agent)
        self.session.headers.setdefault("Accept-Language", "zh-CN,zh;q=0.9")
        self._last_request_at: float | None = None
        self._sleep = time.sleep

    # ---- 对外接口 ----
    def fetch(self, url: str) -> str:
        """抓取页面文本；命中缓存时直接返回。"""
        cache_path = self.cache_path(url)
        if self.settings.use_cache and cache_path.exists():
            return cache_path.read_text(encoding="utf-8")

        last_error: Exception | None = None
        for attempt in range(1, self.settings.max_retries + 1):
            try:
                self._throttle()
                response = self.session.get(url, timeout=self.settings.timeout)
                response.raise_for_status()
                text = self._decode(response)
                self._write_cache(cache_path, text)
                return text
            except requests.RequestException as exc:
                last_error = exc
                logger.warning(
                    "请求失败（第 %s/%s 次）：%s（%s）",
                    attempt,
                    self.settings.max_retries,
                    url,
                    exc,
                )
                if attempt < self.settings.max_retries:
                    self._sleep(self.settings.backoff_base * attempt)

        raise FetchError(f"多次重试后仍无法获取：{url}") from last_error

    def fetch_list_page(self, page: int) -> str:
        return self.fetch(self.settings.base_url + f"/page/{page}")

    def fetch_detail(self, film_id: int) -> str:
        return self.fetch(self.settings.base_url + f"/detail/{film_id}")

    # ---- 内部实现 ----
    def cache_path(self, url: str) -> Path:
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
        return Path(self.settings.cache_dir) / f"{digest}.html"

    def _throttle(self) -> None:
        if self._last_request_at is not None:
            wait = self.settings.request_interval - (time.monotonic() - self._last_request_at)
            if wait > 0:
                self._sleep(wait)
        self._last_request_at = time.monotonic()

    @staticmethod
    def _decode(response: requests.Response) -> str:
        content_type = response.headers.get("content-type", "")
        if "charset=" in content_type.lower():
            return response.text
        return response.content.decode("utf-8", errors="replace")

    @staticmethod
    def _write_cache(path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
