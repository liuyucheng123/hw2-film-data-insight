"""FastAPI 应用入口：挂载 API 路由与静态看板。

启动：`python -m app.cli serve` 或 `uvicorn app.main:app --reload`
文档：http://127.0.0.1:8000/docs
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.deps import get_engine
from app.api.routes import router

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_engine()  # 首次启动时建表
    yield


app = FastAPI(
    title="影视作品数据采集与分析平台",
    description="课程作业2：requests + BeautifulSoup 采集，SQLite 存储，pandas 统计，FastAPI 提供接口。",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(router)

if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")
