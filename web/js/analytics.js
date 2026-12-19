/** 同一查询快照的统计。仅统计报送量，不累加跨来源的灾情指标。 */
import { $, esc, icon, state } from "./state.js";
import { updateChart } from "./charts.js";

const count = (n) => n.toLocaleString("zh-CN");
const percent = (n, total) => {
  const fraction = (100 * n) / total;
  return fraction > 0 && fraction < 0.1 ? "&lt;0.1%" : fraction.toFixed(1) + "%";
};

function summary(d) {
  const metrics = [
    ["报送记录", d.summary.total, "条"],
    ["省级区域", d.summary.provinces, "个"],
    ["涉及类别", d.kinds.length, "类"],
    ["随附文件", d.summary.files, "份"],
  ];
  return `<dl class="a-metrics">${metrics
    .map(
      ([label, n, unit]) =>
        `<div><dt>${label}</dt><dd>${count(n)}<small>${unit}</small></dd></div>`,
    )
    .join("")}</dl>`;
}

function daily(days) {
  // API 只返回最近 14 个有记录的发生日。用独立柱标记日期，不跨越缺口连线。
  const peak = Math.max(...days.map((day) => day.n));
  const first = days[0].label;
  const end = days.at(-1).label;
  const crossYear = first.slice(0, 4) !== end.slice(0, 4);
  const dates = days
    .map(({ label, n }) => {
      const title = `${label} · ${count(n)} 条`;
      const height = (100 * n) / peak;
      return `<button type="button" data-day="${esc(label)}" title="${esc(title)}"
      aria-label="筛选 ${esc(title)}" class="a-day ${n === peak ? "a-peak" : ""}">
      <span class="a-bar" data-bar="day-${esc(label)}" style="height:${height}%"><span>${count(n)}</span></span>
      <time datetime="${esc(label)}">${crossYear ? `<b>${esc(label.slice(0, 4))}</b>` : ""}${esc(label.slice(5).replace("-", "/"))}</time>
    </button>`;
    })
    .join("");
  return `<section class="a-daily">
    <h3>按发生日统计<small>报送量 · 条</small></h3>
    <p>${crossYear ? "" : esc(first.slice(0, 4)) + " 年 · "}最近 ${days.length} 个有记录的日期${days.length > 7 ? '<span class="a-pan">左右滑动</span>' : ""}</p>
    <div class="a-dates"><div class="a-bars${crossYear ? " a-years" : ""}">${dates}</div></div>
  </section>`;
}

function kinds(d) {
  const codes = new Map(Object.entries(state.cfg.categories).map(([key, label]) => [label, key]));
  const rows = d.kinds
    .map(({ label, n }) => {
      const code = codes.get(label);
      return `<button type="button" class="a-kind" ${code ? `data-kind="${esc(code)}"` : "disabled"}
      aria-label="筛选${esc(label)}，共 ${count(n)} 条">
      <span>${esc(label)}</span>
      <span class="a-track"><i data-bar="kind-${esc(label)}" style="width:${(100 * n) / d.summary.total}%"></i></span>
      <strong>${count(n)}</strong>
      <small>${percent(n, d.summary.total)}</small>
    </button>`;
    })
    .join("");
  return `<section class="a-kinds"><h3>灾情类别<small>条数 / 占比</small></h3>${rows}</section>`;
}

function areas(d) {
  // 地图接口已按发生时间倒序返回每组最新记录，含无坐标的组。只在完整省名匹配时关联。
  const recent = new Map();
  for (const point of d.points ?? []) {
    const province = point.location.split(" ")[0];
    if (!recent.has(province)) recent.set(province, point);
  }
  const rows = d.areas
    .map(({ label, n }) => {
      const p = recent.get(label);
      return `<div class="a-region">
      <button type="button" data-area="${esc(label)}" aria-label="筛选${esc(label)}">${esc(label)}</button>
      <strong>${count(n)} 条</strong>
      <div class="a-share"><span class="a-track"><i data-bar="area-${esc(label)}" style="width:${(100 * n) / d.summary.total}%"></i></span>${percent(n, d.summary.total)}</div>
      <time>${esc(p?.occurred || "—")}</time>
      ${
        p
          ? `<button type="button" data-report="${esc(p.id)}" aria-label="查看${esc(label)}最近发生的记录，${esc(p.metric)}">
      <span>${esc(p.subtype)} · ${esc(p.metric)}</span>${icon("next", 14)}</button>`
          : "<span>—</span>"
      }
    </div>`;
    })
    .join("");
  return `<section class="a-regions">
    <h3>地区分布<small>按报送量排序</small></h3>
    <div class="a-region a-labels"><span>省级区域</span><span>报送量</span><span>占比</span><span>最近发生时间</span><span>对应记录</span></div>
    ${rows}
  </section>`;
}

export function renderAnalytics(d, { filterBy, openDetail }) {
  const host = $("analysis");
  if (!d.summary.total) {
    updateChart(
      host,
      `<div class="a-empty">${icon("db", 28)}
      <h3>${state.filter ? "没有符合筛选条件的报送" : "暂无可分析的报送"}</h3>
      <p>${state.filter ? "调整筛选条件后再查看统计。" : "接入数据后，可以在这里查看发生日期、类别和地区分布。"}</p></div>`,
    );
    return;
  }

  // 刷新时保留焦点与日期滚动位置。初次窄屏浏览从最近的日期开始。
  const viewport = host.querySelector(".a-dates");
  const offset = viewport && viewport.scrollWidth - viewport.clientWidth - viewport.scrollLeft;
  updateChart(
    host,
    summary(d) + `<div class="a-figures">${daily(d.days)}${kinds(d)}</div>` + areas(d),
  );
  const dates = host.querySelector(".a-dates");
  if (dates !== viewport) dates.scrollLeft = dates.scrollWidth - dates.clientWidth - (offset ?? 0);
  host.onclick = (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    const { day, kind, area, report } = button.dataset;
    if (day) filterBy({ start: day, end: day });
    else if (kind) filterBy({ category: kind });
    else if (area) filterBy({ province: area });
    else if (report) openDetail(report);
  };
}
