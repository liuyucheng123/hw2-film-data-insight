/* 影视数据洞察看板：所有数据来自 /api/v1/*，图表使用 ECharts。 */

const state = {
  page: 1,
  pageSize: 10,
  q: "",
  category: "",
  region: "",
  minScore: "",
};

const charts = new Map();
const $ = (selector) => document.querySelector(selector);
const FONT = '"PingFang SC", "Microsoft YaHei", "Noto Sans SC", "Segoe UI", sans-serif';

const COLORS = {
  indigo: "#4f46e5",
  teal: "#0d9488",
  amber: "#d97706",
  rose: "#e11d48",
  slate: "#64748b",
};

function getChart(id) {
  if (!charts.has(id)) {
    const element = document.getElementById(id);
    if (!element) return null;
    charts.set(id, echarts.init(element));
  }
  return charts.get(id);
}

function baseGrid(extra = {}) {
  return { left: 12, right: 16, top: 24, bottom: 8, containLabel: true, ...extra };
}

function axisStyle() {
  return {
    axisLine: { lineStyle: { color: "#e2e8f0" } },
    axisLabel: { color: "#64748b", fontSize: 11 },
    splitLine: { lineStyle: { color: "#f1f5f9" } },
  };
}

function setOption(id, option) {
  const chart = getChart(id);
  if (chart) chart.setOption(option, true);
}

async function getJSON(url) {
  const response = await fetch(url, { headers: { Accept: "application/json" } });
  if (!response.ok) throw new Error(`${url} 返回 ${response.status}`);
  return response.json();
}

function showError(message) {
  const element = $("#error");
  element.textContent = message;
  element.hidden = !message;
}

/* ---------------- 顶部指标 ---------------- */
function renderKpis(overview) {
  const cards = [
    { label: "作品总数", value: overview.total, unit: "部" },
    { label: "平均评分", value: overview.avg_score ?? "—", unit: "" },
    { label: "平均片长", value: overview.avg_duration ?? "—", unit: "分钟" },
    {
      label: "年份跨度",
      value: overview.year_min ? `${overview.year_min}–${overview.year_max}` : "—",
      unit: "",
    },
  ];
  $("#kpis").innerHTML = cards
    .map(
      (card) => `
        <div class="kpi">
          <div class="label">${card.label}</div>
          <div class="value">${card.value}<small>${card.unit}</small></div>
        </div>`
    )
    .join("");
  $("#source-count").textContent = overview.total;
}

/* ---------------- 图表 ---------------- */
function renderScoreChart(rows) {
  const buckets = rows.map((row) => row.bucket);
  const counts = rows.map((row) => row.count);
  setOption("chart-score", {
    textStyle: { fontFamily: FONT },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    grid: baseGrid(),
    xAxis: { type: "category", data: buckets, ...axisStyle() },
    yAxis: { type: "value", minInterval: 1, ...axisStyle() },
    series: [
      {
        type: "bar",
        data: counts,
        barWidth: "52%",
        itemStyle: {
          borderRadius: [6, 6, 0, 0],
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: COLORS.indigo },
            { offset: 1, color: "#a5b4fc" },
          ]),
        },
        label: { show: true, position: "top", color: "#475569", fontSize: 11 },
      },
    ],
  });
}

function renderCategoryChart(rows) {
  const sorted = [...rows].reverse();
  setOption("chart-category", {
    textStyle: { fontFamily: FONT },
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: (params) => {
        const row = sorted[params[0].dataIndex];
        return `${row.name}<br/>作品数：${row.count}<br/>平均分：${row.avg_score ?? "—"}`;
      },
    },
    grid: baseGrid({ right: 40 }),
    xAxis: { type: "value", minInterval: 1, ...axisStyle() },
    yAxis: {
      type: "category",
      data: sorted.map((row) => row.name),
      ...axisStyle(),
      axisLabel: { color: "#475569", fontSize: 11 },
    },
    series: [
      {
        type: "bar",
        data: sorted.map((row) => row.count),
        barWidth: "55%",
        itemStyle: { borderRadius: [0, 6, 6, 0], color: COLORS.teal },
        label: { show: true, position: "right", color: "#475569", fontSize: 11 },
      },
    ],
  });
}

function renderDecadeChart(rows) {
  setOption("chart-decade", {
    textStyle: { fontFamily: FONT },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    grid: baseGrid(),
    xAxis: {
      type: "category",
      data: rows.map((row) => `${row.decade}s`),
      ...axisStyle(),
    },
    yAxis: { type: "value", minInterval: 1, ...axisStyle() },
    series: [
      {
        type: "bar",
        data: rows.map((row) => row.count),
        barWidth: "48%",
        itemStyle: { borderRadius: [6, 6, 0, 0], color: COLORS.amber },
      },
    ],
  });
}

function renderRegionChart(rows) {
  const top = rows.slice(0, 8);
  setOption("chart-region", {
    textStyle: { fontFamily: FONT },
    tooltip: { trigger: "item", formatter: "{b}<br/>作品数：{c}（{d}%）" },
    legend: { bottom: 0, itemWidth: 10, itemHeight: 10, textStyle: { fontSize: 11 } },
    color: ["#4f46e5", "#0d9488", "#d97706", "#e11d48", "#7c3aed", "#0891b2", "#65a30d", "#94a3b8"],
    series: [
      {
        type: "pie",
        radius: ["42%", "68%"],
        center: ["50%", "44%"],
        avoidLabelOverlap: true,
        itemStyle: { borderColor: "#fff", borderWidth: 2, borderRadius: 6 },
        label: { show: false },
        emphasis: { label: { show: true, fontSize: 13, fontWeight: 600 } },
        data: top.map((row) => ({ name: row.name, value: row.count })),
      },
    ],
  });
}

function renderTrendChart(rows) {
  setOption("chart-trend", {
    textStyle: { fontFamily: FONT },
    tooltip: { trigger: "axis" },
    legend: { top: 0, right: 0, itemWidth: 12, itemHeight: 8, textStyle: { fontSize: 11 } },
    grid: baseGrid({ right: 48, top: 36 }),
    xAxis: { type: "category", data: rows.map((row) => row.year), ...axisStyle() },
    yAxis: [
      { type: "value", minInterval: 1, ...axisStyle() },
      {
        type: "value",
        min: 0,
        max: 10,
        ...axisStyle(),
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: "作品数",
        type: "line",
        smooth: true,
        symbolSize: 6,
        data: rows.map((row) => row.count),
        itemStyle: { color: COLORS.indigo },
        areaStyle: { opacity: 0.12, color: COLORS.indigo },
      },
      {
        name: "平均分",
        type: "line",
        yAxisIndex: 1,
        smooth: true,
        symbolSize: 5,
        data: rows.map((row) => row.avg_score),
        itemStyle: { color: COLORS.amber },
      },
    ],
  });
}

function renderScatterChart(points) {
  setOption("chart-scatter", {
    textStyle: { fontFamily: FONT },
    tooltip: {
      trigger: "item",
      formatter: (params) => {
        const point = points[params.dataIndex];
        return `${point.title}<br/>片长：${point.duration} 分钟<br/>评分：${point.score}`;
      },
    },
    grid: baseGrid({ right: 24, bottom: 24 }),
    xAxis: { type: "value", name: "片长（分钟）", nameTextStyle: { fontSize: 11 }, ...axisStyle() },
    yAxis: { type: "value", name: "评分", min: 4, max: 10, ...axisStyle() },
    series: [
      {
        type: "scatter",
        symbolSize: 9,
        data: points.map((point) => [point.duration, point.score]),
        itemStyle: { color: COLORS.rose, opacity: 0.55, borderColor: "#fff", borderWidth: 1 },
      },
    ],
  });
}

function renderPeopleChart(id, rows, color) {
  const sorted = [...rows].reverse();
  setOption(id, {
    textStyle: { fontFamily: FONT },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    grid: baseGrid({ right: 36 }),
    xAxis: { type: "value", minInterval: 1, ...axisStyle() },
    yAxis: { type: "category", data: sorted.map((row) => row.name), ...axisStyle() },
    series: [
      {
        type: "bar",
        data: sorted.map((row) => row.count),
        barWidth: "55%",
        itemStyle: { borderRadius: [0, 6, 6, 0], color },
        label: { show: true, position: "right", color: "#475569", fontSize: 11 },
      },
    ],
  });
}

/* ---------------- 筛选器选项 ---------------- */
function fillSelect(id, rows, label) {
  const select = document.getElementById(id);
  const current = select.value;
  select.innerHTML =
    `<option value="">全部${label}</option>` +
    rows.map((row) => `<option value="${row.name}">${row.name}</option>`).join("");
  if ([...select.options].some((option) => option.value === current)) select.value = current;
}

/* ---------------- 列表 ---------------- */
function scoreClass(score) {
  if (score == null) return "";
  if (score >= 9) return "high";
  if (score >= 8) return "mid";
  return "";
}

function renderFilmTable(data) {
  const body = $("#film-body");
  if (!data.items.length) {
    body.innerHTML = `<tr><td colspan="7" class="empty">没有符合条件的作品，试试调整筛选条件。</td></tr>`;
  } else {
    const start = (data.page - 1) * data.page_size;
    body.innerHTML = data.items
      .map(
        (film, index) => `
        <tr>
          <td>${start + index + 1}</td>
          <td>
            <div class="film-title">
              <strong>${escapeHtml(film.title)}</strong>
              <small>${escapeHtml(film.title_en || "")}</small>
            </div>
          </td>
          <td>${film.categories
            .slice(0, 3)
            .map((name) => `<span class="chip">${escapeHtml(name)}</span>`)
            .join("")}</td>
          <td>${escapeHtml(film.region || "—")}</td>
          <td>${film.release_date ? film.release_date.slice(0, 4) : "—"}</td>
          <td>${film.duration_minutes ? `${film.duration_minutes} 分钟` : "—"}</td>
          <td><span class="score ${scoreClass(film.score)}">${film.score ?? "—"}</span></td>
        </tr>`
      )
      .join("");
  }
  $("#list-summary").textContent = `共 ${data.total} 部 · 第 ${data.page}/${data.total_pages} 页`;
  $("#pager").innerHTML = `
    <button class="btn secondary" id="prev-page" ${data.page <= 1 ? "disabled" : ""}>上一页</button>
    <span>${data.page} / ${data.total_pages}</span>
    <button class="btn secondary" id="next-page" ${data.page >= data.total_pages ? "disabled" : ""}>下一页</button>
  `;
  $("#prev-page")?.addEventListener("click", () => {
    state.page = Math.max(1, state.page - 1);
    loadFilms();
  });
  $("#next-page")?.addEventListener("click", () => {
    state.page += 1;
    loadFilms();
  });
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[char]);
}

async function loadFilms() {
  const params = new URLSearchParams({ page: state.page, page_size: state.pageSize });
  if (state.q) params.set("q", state.q);
  if (state.category) params.set("category", state.category);
  if (state.region) params.set("region", state.region);
  if (state.minScore) params.set("min_score", state.minScore);

  try {
    const data = await getJSON(`/api/v1/films?${params.toString()}`);
    renderFilmTable(data);
    showError("");
  } catch (error) {
    showError(`列表加载失败：${error.message}`);
  }
}

async function loadStats() {
  const stats = await getJSON("/api/v1/stats");
  renderKpis(stats.overview);
  renderScoreChart(stats.score_distribution);
  renderCategoryChart(stats.category_stats);
  renderDecadeChart(stats.decade_stats);
  renderRegionChart(stats.region_stats);
  renderTrendChart(stats.yearly_trend);
  renderScatterChart(stats.scatter);
  renderPeopleChart("chart-actors", stats.actor_stats, COLORS.indigo);
  renderPeopleChart("chart-directors", stats.director_stats, COLORS.teal);
  fillSelect("category", stats.category_stats, "类型");
  fillSelect("region", stats.region_stats, "地区");
}

function bindFilters() {
  let timer = null;
  $("#search").addEventListener("input", (event) => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      state.q = event.target.value.trim();
      state.page = 1;
      loadFilms();
    }, 300);
  });

  for (const [id, key] of [
    ["category", "category"],
    ["region", "region"],
    ["min-score", "minScore"],
  ]) {
    document.getElementById(id).addEventListener("change", (event) => {
      state[key] = event.target.value;
      state.page = 1;
      loadFilms();
    });
  }

  $("#reset").addEventListener("click", () => {
    Object.assign(state, { q: "", category: "", region: "", minScore: "", page: 1 });
    $("#search").value = "";
    $("#category").value = "";
    $("#region").value = "";
    $("#min-score").value = "";
    loadFilms();
  });

  window.addEventListener("resize", () => charts.forEach((chart) => chart.resize()));
}

async function bootstrap() {
  bindFilters();
  try {
    await loadStats();
  } catch (error) {
    showError(`统计接口不可用：${error.message}。请先运行 python -m app.cli collect 采集数据。`);
  }
  await loadFilms();
}

bootstrap();
