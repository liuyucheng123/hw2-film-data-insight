# 影视作品数据采集与分析平台（hw2-film-data-insight）

《Internet应用开发》（23306046）作业2 · 方向二：使用 Python 开发应用。

> 一条完整的数据链路：**requests + BeautifulSoup 采集 → 清洗 → SQLite 存储 → pandas 统计 → FastAPI 接口 → ECharts 看板**。
> 对应课程章节：第五章 5.3（爬虫与数据分析）、5.4（Flask/FastAPI 服务）、5.5（AI Agent 工具链基础）。

当前数据概览：**100 部影视作品**，平均评分 **8.97**，覆盖 **1939–2020** 年、**10 个地区**、**12 种类型**。

---

## 一、需求分析

### 1.1 背景

影视作品的评分、类型、地区、年代与主创信息通常分散在页面里，人工整理成本高，也难以回答“哪个年代高分片多”“哪些演员作品质量稳定”这类问题。

本项目选择课程示例使用的练习站 Scrape Center（`https://ssr1.scrape.center`，共 100 条服务端渲染的影视数据），把「采集 → 存储 → 分析 → 可视化」做成可重复运行的链路，并保留离线快照，保证断网时也能完整演示。

### 1.2 目标与功能需求

| 编号 | 需求 | 实现 |
| --- | --- | --- |
| F1 | 从列表页与详情页采集影视数据 | `app/crawler/fetcher.py` + `parsers.py` |
| F2 | 采集过程礼貌、可重试、可缓存 | 限速 1 次/秒、退避重试 3 次、URL 级 HTML 缓存 |
| F3 | 重复采集不产生重复数据 | 以站点 film id 为主键的幂等 upsert（`app/crawler/store.py`） |
| F4 | 记录每次采集批次 | `crawl_runs` 表，成功/失败都留痕 |
| F5 | 多维度统计 | 评分分布、类型、年代、地区、年度趋势、演员/导演 Top、片长-评分散点（`app/analysis/stats.py`） |
| F6 | 提供 REST API 与自动文档 | FastAPI 路由 + `/docs`（`app/api/routes.py`） |
| F7 | 数据可视化看板 | 原生 HTML/CSS/JS + 本地 ECharts（`web/`） |
| F8 | 断网可演示 | `data/snapshot/films.json` 离线快照 + `collect --offline` |

### 1.3 非功能需求

- **合规**：只抓公开页面、不登录、不绕过验证码，遵守 1 次/秒 频率；
- **可复现**：依赖固定版本，数据库与缓存不入库，克隆后两条命令即可重建；
- **可测试**：解析、入库、统计、API 全部有 pytest 覆盖，测试用真实页面 fixture，不访问网络；
- **可解释**：每层职责单一，数据从 HTML 到看板可逐层追踪。

---

## 二、方案设计

### 2.1 总体架构

```mermaid
flowchart LR
    A[列表页 /page/1..10] -->|requests 限速抓取| B[FilmFetcher]
    A2[详情页 /detail/id] -->|失败退化为列表字段| B
    B --> C[本地 HTML 缓存]
    B --> D[BeautifulSoup 解析器]
    D --> E[FilmDetail 领域对象]
    E --> F[SQLite 幂等入库]
    F --> G[(films / crawl_runs)]
    G --> H[pandas 统计聚合]
    H --> I[FastAPI /api/v1/*]
    I --> J[ECharts 看板]
    G --> K[离线快照 films.json]
    K --> F
```

### 2.2 模块职责

| 模块 | 职责 | 关键文件 |
| --- | --- | --- |
| 配置 | 数据源、路径、限速与重试参数集中管理 | `app/config.py` |
| 请求层 | 会话复用、限速、重试、缓存、编码处理 | `app/crawler/fetcher.py` |
| 解析层 | 列表页/详情页 CSS 选择器，字段容错 | `app/crawler/parsers.py` |
| 入库层 | 领域对象 → 数据行，幂等 upsert | `app/crawler/store.py` |
| 管线 | 列表→详情→入库，批次记录，离线快照 | `app/crawler/pipeline.py` |
| 统计层 | DataFrame 清洗与聚合，输出 JSON | `app/analysis/stats.py` |
| 接口层 | 列表/详情/统计/批次/健康检查 | `app/api/routes.py` |
| 看板 | 指标卡、7 类图表、筛选与分页列表 | `web/index.html`、`web/app.js` |
| 命令行 | collect / analyze / export-snapshot / serve | `app/cli.py` |

### 2.3 数据模型

```mermaid
erDiagram
    FILMS {
        int id PK "站点 film id"
        string title
        string title_en
        string categories "逗号分隔"
        string region
        int duration_minutes
        date release_date
        float score
        text summary
        string directors "逗号分隔"
        text actors "逗号分隔"
        string cover_url
        string detail_url
        datetime crawled_at
        datetime updated_at
    }
    CRAWL_RUNS {
        int id PK
        datetime started_at
        datetime finished_at
        int pages
        int inserted
        int updated
        string status "RUNNING/SUCCESS/FAILED"
        text error
    }
```

### 2.4 采集策略

1. **限速**：用 `time.monotonic()` 计算间隔，默认 1 次/秒；缓存命中不请求；
2. **重试**：`requests.RequestException` 最多重试 3 次，退避 1.5s、3s；
3. **缓存**：URL 的 sha256 前 16 位作为文件名存到 `data/cache/`，重复运行直接命中；
4. **详情失败退化**：某条详情页多次失败时，用列表页字段构造记录（无简介），整批不中断；
5. **编码**：站点声明 utf-8；若响应头无 charset 则按 utf-8 解码，避免中文乱码。

### 2.5 统计口径

- **评分分档**：`[0,6) [6,7) [7,8) [8,9) [9,10]`；
- **类型/演员/导演**：把逗号分隔字段 `explode` 后计数，类型另算平均分；
- **年代**：上映年份整除 10；
- **年度趋势**：按上映年份分组，输出作品数与平均分；
- **散点**：片长（分钟）为横轴、评分为纵轴，每点一部作品；
- **空数据**：所有接口返回固定结构（计数 0、列表为空），前端不需要特殊分支。

### 2.6 接口设计

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | 健康检查，返回数据量与数据源 |
| GET | `/api/v1/meta` | 数据源元信息与文档入口 |
| GET | `/api/v1/films` | 列表，支持 `q`、`category`、`region`、`min_score`、`year_from`、`year_to`、`page`、`page_size` |
| GET | `/api/v1/films/{id}` | 单条详情，不存在返回 404 |
| GET | `/api/v1/stats` | 看板所需的全部统计 |
| GET | `/api/v1/crawl/runs` | 最近采集批次（默认 10 条） |
| GET | `/docs` | Swagger 自动文档 |

### 2.7 合规说明

- 目标站是课程示例使用的公开练习站，未涉及登录与付费内容；
- 采集频率默认 1 次/秒，出错退避，避免对站点造成压力；
- 结果仅用于课程数据分析演示，README 与页面页脚均注明数据来源；
- 如站点后续改版或下线，离线快照（`data/snapshot/films.json`）仍可保证作业可运行。

---

## 三、目录结构

```text
hw2-film-data-insight/
├─ app/
│  ├─ analysis/stats.py      # pandas 清洗与聚合
│  ├─ api/                   # FastAPI 路由、响应模型、依赖
│  ├─ crawler/               # 请求层、解析器、入库、管线
│  ├─ cli.py                 # collect / analyze / export-snapshot / serve
│  ├─ config.py              # 数据源与采集参数
│  ├─ db.py                  # 引擎与会话工厂
│  ├─ main.py                # FastAPI 应用与静态看板挂载
│  └─ models.py              # SQLAlchemy 模型
├─ data/
│  ├─ fixtures/              # 真实页面 HTML（供解析测试，不联网）
│  ├─ snapshot/films.json    # 100 条离线快照
│  └─ films.db               # SQLite（不入库，由采集生成）
├─ tests/                    # pytest：请求层、解析、入库、统计、API
├─ web/                      # 看板：index.html / styles.css / app.js / vendor
├─ docs/答辩要点.md
├─ AI_USAGE.md
├─ requirements.txt
├─ requirements-dev.txt
└─ README.md
```

---

## 四、快速开始

### 4.1 环境

- Python ≥ 3.11（开发与验证使用 3.14.3）
- Windows / macOS / Linux 均可，无外部数据库依赖

### 4.2 安装与初始化

```bash
python -m venv .venv
.venv\Scripts\activate                # macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
```

### 4.3 采集数据

在线采集（约 2–5 分钟，遵守 1 次/秒）：

```bash
python -m app.cli collect --pages 10
```

断网演示时使用离线快照：

```bash
python -m app.cli collect --offline
```

### 4.4 统计与启动

```bash
python -m app.cli analyze             # 生成 data/analysis/stats.json
python -m app.cli serve               # http://127.0.0.1:8000
```

打开 <http://127.0.0.1:8000> 看板，<http://127.0.0.1:8000/docs> 查看自动生成的接口文档。

### 4.5 重新导出快照

```bash
python -m app.cli export-snapshot     # data/films.db -> data/snapshot/films.json
```

---

## 五、接口示例

```bash
curl "http://127.0.0.1:8000/api/v1/films?q=霸王&min_score=9&page_size=3"
curl "http://127.0.0.1:8000/api/v1/films/1"
curl "http://127.0.0.1:8000/api/v1/stats"
curl "http://127.0.0.1:8000/api/v1/crawl/runs?limit=3"
```

列表响应字段：

```json
{
  "items": [
    {
      "id": 1,
      "title": "霸王别姬",
      "title_en": "Farewell My Concubine",
      "categories": ["剧情", "爱情"],
      "region": "中国内地、中国香港",
      "release_date": "1993-07-26",
      "duration_minutes": 171,
      "score": 9.5
    }
  ],
  "total": 100,
  "page": 1,
  "page_size": 20,
  "total_pages": 5
}
```

---

## 六、测试

```bash
pytest
```

当前 **27 项测试**，覆盖：

- 请求层：缓存命中、重试后成功、重试耗尽抛错、URL 拼接；
- 解析层：真实列表页 10 条字段、详情页简介/导演/演员、空 HTML、标题与地区时长拆分；
- 入库层：行字段拼接、重复采集只更新不重复、批量新增/更新计数；
- 统计层：总览、类型与主创排行、评分分档、年代、空数据结构；
- API：健康检查、分页与排序、四类筛选、详情 404、统计结构、批次列表、首页可访问。

测试不访问网络：解析用 `data/fixtures/` 的真实页面快照，API 用临时 SQLite + 依赖覆盖。

---

## 七、数据字典

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | int | 站点 film id，主键 |
| `title` | str | 中文名 |
| `title_en` | str? | 英文名，没有则为空 |
| `categories` | str | 类型，逗号分隔（接口返回数组） |
| `region` | str? | 出品地区 |
| `duration_minutes` | int? | 片长（分钟） |
| `release_date` | date? | 上映日期 |
| `score` | float? | 评分（0–10） |
| `summary` | str? | 剧情简介 |
| `directors` | str? | 导演，逗号分隔（接口返回数组） |
| `actors` | str? | 演员，逗号分隔（接口返回数组） |
| `crawled_at` / `updated_at` | datetime | 采集与更新时间（UTC） |

---

## 八、已知限制与后续可扩展

- 只覆盖单个练习站点的 100 条数据，字段有限（无票房、评论数）；
- 未做增量采集调度（可加 APScheduler/定时任务，按 `crawl_runs` 记录增量）；
- 未做用户体系与权限（课程作业不需要）；
- 数据以 SQLite 单文件存储，规模再大应迁移到 PostgreSQL；
- 快照仅保留必要字段，图片仅存 URL，不下载封面。

---

## 九、AI 使用声明

本项目在开发过程中使用了 AI 编程工具辅助，具体工具、用途、采用程度见 [`AI_USAGE.md`](./AI_USAGE.md)。所有提交代码均已阅读、运行验证，并准备了 [`docs/答辩要点.md`](./docs/答辩要点.md) 以应对课程抽查答辩。

---

## 十、参考

- 课程讲义第五章 5.3/5.4/5.5；示例 `py-spider`、`data-analysis`、`flask-fastapi`。
- 练习站：<https://ssr1.scrape.center/>
- FastAPI、SQLAlchemy、pandas、ECharts 官方文档。
