/**
 * 左侧五类分类导航、筛选标签条与可配置列的分页明细表。
 */

import {
  $,
  CARRIER_ICONS,
  CAT_ICONS,
  COLS,
  COL_WIDTHS,
  dismiss,
  esc,
  field,
  icon,
  on,
  small,
  state,
} from "./state.js";

export function renderCategories(onApply) {
  $("categories").innerHTML = Object.entries({ 0: "全部灾情", ...state.cfg.categories })
    .map(
      ([k, v]) =>
        `<button data-cat="${k === "0" ? "" : k}" title="${esc(v)}">${icon(CAT_ICONS[k] || "list")}<span>${esc(v)}</span><i></i><b></b></button>`,
    )
    .join("");
  $("categories").onclick = (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    field("category").value = b.dataset.cat;
    dismiss();
    onApply();
  };
}

let renderedFilter;

/** 同一组筛选项贯穿总览、地图与明细；清除分类保留其余条件。 */
export function renderChips() {
  if (renderedFilter === state.filter) return;
  renderedFilter = state.filter;
  const labels = {
    source: state.cfg.sources,
    carrier: state.cfg.carriers,
    category: state.cfg.categories,
    status: { expired: "失效", archived: "归档" },
  };
  const params = new URLSearchParams(state.filter);
  const values = [...params];
  $("chips").innerHTML =
    values
      .map(
        ([k, v]) =>
          `<button data-remove="${esc(k)}">${esc(labels[k]?.[v] || ({ start: "自 ", end: "至 " }[k] || "") + v)}${icon("close", 13)}</button>`,
      )
      .join("") + (values.length ? '<button data-remove="all">重置筛选</button>' : "");
  const category = params.get("category") || "";
  document.querySelectorAll("[data-cat]").forEach((b) => {
    b.classList.toggle("active", category === b.dataset.cat);
    b.setAttribute("aria-pressed", String(category === b.dataset.cat));
  });
}

let previousTable;
export function renderTable(d, onLoad) {
  const show = (i) => innerWidth <= 740 || !state.hiddenCols.has(i);
  const signature = JSON.stringify([
    d.items,
    d.summary.total,
    d.size,
    state.page,
    COLS.map((_, i) => show(i)),
    small(),
    Boolean(state.filter),
  ]);
  if (previousTable === signature) return;
  previousTable = signature;
  const focused = document.activeElement.closest("#management [data-id], #pager button, #size");
  const oldRows = new Map(Array.from($("list").rows, (row) => [row.dataset.row, row.textContent]));
  const visibleCount = COLS.filter((_, i) => show(i)).length;
  const width = COL_WIDTHS.reduce((s, x, i) => s + (show(i) ? x : 0), 0);
  const host = $("grid").querySelector("table");
  host.style.minWidth = width + "px";
  host.querySelector("colgroup").innerHTML = COL_WIDTHS.map((x, i) =>
    show(i) ? `<col style="width:${(x * 100) / width}%">` : "",
  ).join("");
  host.querySelector("thead tr").innerHTML = COLS.map((name, i) =>
    show(i) ? `<th>${name}</th>` : "",
  ).join("");

  $("list").innerHTML =
    d.items
      .map((r) => {
        const loc = r.location.split(" ");

        const cells = [
          `${r.occurred.slice(0, 10)}<small>${r.occurred.slice(11)}</small>`,
          `<span title="${esc(r.location)}">${esc(loc[0] + " " + (loc[2] || ""))}</span><small title="${esc(r.location)}">${esc(loc.slice(3).join(" "))}</small>`,
          `<span title="${esc(r.origin)}">${esc(r.origin)}</span>`,
          `<span class="badge">${esc(r.kind)}</span>`,
          `${esc(r.subtype)}<small>${esc(r.metric)}</small>`,
          esc(r.desc) || "—",
          `<span class="type">${icon(CARRIER_ICONS[r.carrier] || "file", 16)}${esc(r.form)}</span>`,
          `<button class="link" data-id="${r.id}" aria-label="查看${esc(r.location)}报送详情" title="查看详情">${icon("next", 16)}</button>`,
        ];
        return `<tr data-row="${r.id}">${cells.map((x, i) => (show(i) ? `<td data-col="${i}"${i === 5 ? ` title="${esc(r.desc)}"` : ""}>${x}</td>` : "")).join("")}</tr>`;
      })
      .join("") ||
    `<tr><td colspan="${visibleCount}" class="empty">${state.filter ? "没有匹配记录，请调整筛选条件" : "暂无报送，可通过「接入数据」导入表格或附件。"}</td></tr>`;

  for (const row of $("list").rows) {
    if (
      row.dataset.row &&
      oldRows.has(row.dataset.row) &&
      oldRows.get(row.dataset.row) !== row.textContent
    )
      row.classList.add("updated");
  }
  const total = Math.max(1, Math.ceil(d.summary.total / d.size));
  const pages = Array.from(
    { length: Math.min(small() ? 3 : 5, total) },
    (_, i) => Math.max(1, Math.min(state.page - (small() ? 1 : 2), total - (small() ? 2 : 4))) + i,
  );
  $("pager").innerHTML =
    `<small id="pageInfo">共 ${d.summary.total} 条　第 ${state.page} / ${total} 页</small><span class="space"></span><select aria-label="每页数量" id="size">${[10, 20, 50].map((n) => `<option ${n === state.size ? "selected" : ""} value="${n}">${n} 条/页</option>`).join("")}</select><button id="prev" aria-label="上一页" ${state.page <= 1 ? "disabled" : ""}>${icon("prev", 14)}</button>${pages.map((n) => `<button data-page="${n}" class="${state.page === n ? "on" : ""}">${n}</button>`).join("")}<button id="next" aria-label="下一页" ${state.page >= total ? "disabled" : ""}>${icon("next", 14)}</button>`;
  if (focused) {
    const target = focused.id
      ? $(focused.id)
      : [...$("management").querySelectorAll("[data-id],[data-page]")].find((b) =>
          focused.dataset.id
            ? b.dataset.id === focused.dataset.id
            : b.dataset.page === focused.dataset.page,
        );
    const fallback = $("pager").querySelector(".on");
    (target && !target.disabled ? target : fallback)?.focus({ preventScroll: true });
  }
  $("size").onchange = (e) => {
    state.size = Number(e.target.value);
    onLoad(1);
  };
  on("prev", () => onLoad(state.page - 1));
  on("next", () => onLoad(state.page + 1));
}
