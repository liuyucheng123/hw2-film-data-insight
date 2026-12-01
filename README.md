# 影视作品数据采集与分析平台

《Internet应用开发》（23306046）作业2 · 方向二：使用 Python 开发应用。

> 计划中的完整形态：**requests + BeautifulSoup 采集 → SQLite 存储 → pandas 统计 → FastAPI 接口 → ECharts 看板**。
> 本仓库按功能分阶段提交，当前进度见下方“提交进度”。

## 数据源与合规

- 数据源：Scrape Center 练习站（`https://ssr1.scrape.center`），课程示例使用的教学站点，共 100 条影视数据；
- 只抓取公开列表页与详情页，不登录、不绕过验证码；
- 默认限速 1 次/秒，失败退避重试，响应写入本地缓存，避免重复请求；
- 采集结果仅用于课程作业的数据分析演示。

## 快速开始

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt
pytest
```

（完整运行方式随后续提交补充。）

## 提交进度

- [x] 项目结构与依赖
- [ ] 请求层（限速 / 重试 / 缓存）
- [ ] 列表与详情解析
- [ ] SQLite 入库
- [ ] pandas 统计
- [ ] FastAPI 接口
- [ ] ECharts 看板
- [ ] 测试与文档完善

详见 `AI_USAGE.md` 与后续补充的设计文档。
