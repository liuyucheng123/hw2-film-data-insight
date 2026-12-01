"""命令行入口：collect / analyze / export-snapshot / serve。"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from app.analysis.stats import compute_stats, save_stats
from app.config import DATA_DIR, DB_PATH
from app.crawler.pipeline import SNAPSHOT_PATH, collect, export_snapshot
from app.db import create_db_engine, database_url, init_db, make_session_factory
from app.models import Film

DEFAULT_ANALYSIS_PATH = DATA_DIR / "analysis" / "stats.json"


def configure_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def load_films(db_path: Path = DB_PATH) -> list[Film]:
    engine = create_db_engine(database_url(db_path))
    init_db(engine)
    session_factory = make_session_factory(engine)
    with session_factory() as session:
        return list(session.query(Film).order_by(Film.id.asc()).all())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="film-data-insight",
        description="影视作品数据采集与分析平台（课程作业2）",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="输出调试日志")
    subparsers = parser.add_subparsers(dest="command", required=True)

    collect_parser = subparsers.add_parser("collect", help="采集数据并入库")
    collect_parser.add_argument("--pages", type=int, default=10, help="采集列表页数（默认 10）")
    collect_parser.add_argument(
        "--offline", action="store_true", help="使用离线快照，不访问网络"
    )
    collect_parser.add_argument("--db", type=Path, default=DB_PATH, help="SQLite 文件路径")
    collect_parser.add_argument(
        "--snapshot", type=Path, default=SNAPSHOT_PATH, help="离线快照 JSON 路径"
    )

    analyze_parser = subparsers.add_parser("analyze", help="计算统计指标并写出 JSON")
    analyze_parser.add_argument("--db", type=Path, default=DB_PATH)
    analyze_parser.add_argument("--out", type=Path, default=DEFAULT_ANALYSIS_PATH)

    export_parser = subparsers.add_parser("export-snapshot", help="从数据库导出离线快照")
    export_parser.add_argument("--db", type=Path, default=DB_PATH)
    export_parser.add_argument("--out", type=Path, default=SNAPSHOT_PATH)

    serve_parser = subparsers.add_parser("serve", help="启动 FastAPI 服务与看板")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8000)
    serve_parser.add_argument("--reload", action="store_true", help="开发模式自动重载")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    configure_logging(args.verbose)

    if args.command == "collect":
        result = collect(
            pages=args.pages, db_path=args.db, offline=args.offline, snapshot_path=args.snapshot
        )
        print(
            f"采集完成：{result.films} 条（新增 {result.inserted}，更新 {result.updated}），"
            f"数据库 {args.db}"
        )
        return 0

    if args.command == "analyze":
        films = load_films(args.db)
        if not films:
            print("数据库为空，请先运行 collect")
            return 1
        stats = compute_stats(films)
        save_stats(stats, args.out)
        overview = stats["overview"]
        print(
            f"统计完成：共 {overview['total']} 部，平均分 {overview['avg_score']}，"
            f"输出 {args.out}"
        )
        for row in stats["category_stats"][:3]:
            print(f"  类型 Top：{row['name']} {row['count']} 部（均分 {row['avg_score']}）")
        return 0

    if args.command == "export-snapshot":
        films = load_films(args.db)
        if not films:
            print("数据库为空，请先运行 collect")
            return 1
        count = export_snapshot(films, args.out)
        print(f"已导出 {count} 条到 {args.out}")
        return 0

    if args.command == "serve":
        import uvicorn

        uvicorn.run(
            "app.main:app",
            host=args.host,
            port=args.port,
            reload=args.reload,
            log_level="debug" if args.verbose else "info",
        )
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
