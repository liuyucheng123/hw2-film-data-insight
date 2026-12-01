"""API 依赖：数据库会话与引擎。"""

from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.config import DB_PATH
from app.db import create_db_engine, database_url, init_db, make_session_factory


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    engine = create_db_engine(database_url(DB_PATH))
    init_db(engine)
    return engine


def get_db() -> Generator[Session, None, None]:
    session_factory = make_session_factory(get_engine())
    with session_factory() as session:
        yield session
