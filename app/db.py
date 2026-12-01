"""数据库连接与初始化。"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import DB_PATH
from app.models import Base


def database_url(path: Path | str = DB_PATH) -> str:
    return f"sqlite:///{Path(path).as_posix()}"


def create_db_engine(url: str | None = None, *, echo: bool = False) -> Engine:
    db_url = url or database_url()
    connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
    return create_engine(db_url, echo=echo, future=True, connect_args=connect_args)


def init_db(engine: Engine) -> None:
    Base.metadata.create_all(engine)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False, class_=Session)
