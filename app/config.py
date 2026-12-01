"""项目级配置：路径、数据源与采集参数。

所有参数集中在 dataclass 中，便于测试时替换，也便于之后改成环境变量/配置文件。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
FIXTURE_DIR = DATA_DIR / "fixtures"
CACHE_DIR = DATA_DIR / "cache"
ANALYSIS_DIR = DATA_DIR / "analysis"
DB_PATH = DATA_DIR / "films.db"

DATA_SOURCE = "Scrape Center（课程练习站）"
BASE_URL = "https://ssr1.scrape.center"
LIST_URL_TEMPLATE = BASE_URL + "/page/{page}"
DETAIL_URL_TEMPLATE = BASE_URL + "/detail/{film_id}"

# 站点声明 100 条数据、每页 10 条
TOTAL_PAGES = 10
PAGE_SIZE = 10


@dataclass(frozen=True)
class CrawlSettings:
    """采集参数：默认遵守 1 次/秒 的礼貌频率，失败重试 3 次。"""

    base_url: str = BASE_URL
    request_interval: float = 1.0
    timeout: float = 20.0
    max_retries: int = 3
    backoff_base: float = 1.5
    user_agent: str = (
        "hw2-film-data-insight/1.0 (course project; polite crawler; contact: 24122603@shu.edu.cn)"
    )
    cache_dir: Path = field(default_factory=lambda: CACHE_DIR)
    use_cache: bool = True


DEFAULT_SETTINGS = CrawlSettings()
