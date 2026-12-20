/**
 * 总览统计卡片、14 日 SVG 趋势图与 CSS conic-gradient 类别分布环。
 */

import { $, COLORS, icon, state } from "./state.js";

export function plot() {
  const el = $("trend");
  if (!el || !el.clientWidth || !state.last) return;
  const data = state.last.days.map((d) => [d.label, d.n]);
  const w = el.clientWidth;
  const h = el.clientHeight;
  const baseline = h - 28;
  if (!data.length) {
    el.innerHTML = '<div class="pie muted">暂无记录</div>';
    return;
  }
  const step = Math.ceil(Math.max(...data.map((a) => a[1])) / 4);
  const X = (i) => (data.length === 1 ? w / 2 : 32 + ((w - 56) * i) / (data.length - 1));
  const Y = (n) => baseline - (n / (4 * step)) * (baseline - 15);
  const points = data.map(([, n], i) => `${X(i)},${Y(n)}`).join(" ");
  const gap = Math.max(1, Math.ceil((data.length * 45) / Math.max(1, w - 50)));
  el.innerHTML = `<svg width="${w}" height="${h}" aria-label="灾情记录趋势"><defs><linearGradient id="area" x2="0" y2="1"><stop stop-color="#1462ec" stop-opacity=".19"/><stop offset="1" stop-color="#1462ec" stop-opacity=".02"/></linearGradient></defs>
 ${[0, 1, 2, 3, 4].map((n) => `<path d="M30 ${Y(n * step)}H${w - 14}" stroke="#e8eaf0"/><text x="18" text-anchor="end" y="${Y(n * step) + 4}">${step * n}</text>`).join("")}
 <polygon fill="url(#area)" points="${X(0)},${baseline} ${points} ${X(data.length - 1)},${baseline}"/><polyline points="${points}" stroke="#0052d9" stroke-width="2.3" fill="none" stroke-linejoin="round"/>
 ${data.map(([day, n], i) => `<g data-act="day:${day}" data-tip="${day}　${n} 条"><circle cx="${X(i)}" cy="${Y(n)}" r="3" stroke="#0052d9" stroke-width="2" fill="white"/>${(data.length - 1 - i) % gap === 0 ? `<text x="${X(i)}" y="${h - 5}" text-anchor="middle">${day.slice(5).replace("-", "/")}</text>` : ""}<rect x="${X(i) - Math.min(21, (w - 56) / data.length / 2)}" y="0" width="${Math.min(42, (w - 56) / data.length)}" height="${baseline}" fill="transparent"/></g>`).join("")}</svg><div class="tip" hidden></div>`;
  const t = el.querySelector(".tip");
  el.querySelectorAll("g").forEach((g) => {
    g.onmouseenter = () => {
      const c = g.firstChild;
      t.hidden = false;
      t.textContent = g.dataset.tip;
      t.style.left = Math.max(0, Math.min(w - 152, Number(c.getAttribute("cx")) - 70)) + "px";
      t.style.top = Math.max(4, Number(c.getAttribute("cy")) - 42) + "px";
    };
    g.onmouseleave = () => (t.hidden = true);
  });
}

export function renderCharts(d) {
  const s = d.summary;
  const nums = [s.total, s.events, s.provinces, s.files];
  const labels = ["灾情记录", "地区与震发时间组合", "涉及省级区域", "附件数量"];
  const values = d.days.map((a) => a.n);
  const maxVal = Math.max(...values, 1);
  const x = values
    .map(
      (n, i) => `${(i * 98) / Math.max(values.length - 1, 1) + 1},${40 - (34 * n) / maxVal}`,
    )
    .join(" ");
  const mini = `<svg class="mini" viewBox="0 0 100 44"><polygon fill="#ffffff24" points="1,44 ${x} 99,44"/><polyline points="${x}" stroke="#fff" stroke-width="2" fill="none"/></svg>`;
  $("summary").innerHTML = nums
    .map(
      (n, i) =>
        `<div class="card stat"><div><span>${labels[i]}</span><strong>${n.toLocaleString()}</strong></div>${i === 0 && n ? mini : `<div class="round">${icon(["db", "wave", "pin", "file"][i], 24)}</div>`}</div>`,
    )
    .join("");
  $("stats").innerHTML = labels
    .map((l, i) => `<div class="kv"><span>${l}</span><b>${nums[i]}</b></div>`)
    .join("");

  const counts = Object.values(state.cfg.categories).map(
    (name) => d.kinds.find((x) => x.label === name)?.n || 0,
  );
  let end = 0;
  const fill = counts
    .map((n, i) => {
      const start = end;
      end += (100 * n) / (s.total || 1);
      return n
        ? `${COLORS[i % COLORS.length]} ${start}% ${Math.max(start, end - 0.35)}%,white ${Math.max(start, end - 0.35)}% ${end}%`
        : "";
    })
    .filter(Boolean)
    .join(",");

  $("distribution").innerHTML =
    `<div class="pie"><div class="ring" style="background:${fill ? "conic-gradient(" + fill + ")" : "#edf0f5"}"><div class="hole"><b>${s.total}</b><small>记录总数</small></div></div><div class="legend">${Object.entries(
      state.cfg.categories,
    )
      .map(
        ([k, name], i) =>
          `<button data-kind="${k}"><i style="background:${COLORS[i % COLORS.length]}"></i>${name}<span class="space"></span><b>${counts[i]}</b><small>${+((counts[i] * 100) / (s.total || 1)).toFixed(1)}%</small></button>`,
      )
      .join("")}</div></div>`;
  if (state.view === "home") plot();
}
