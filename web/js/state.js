/**
 * 共享前端状态、DOM 快捷方法、HTML 转义与 SVG 图标库。
 */

export const $ = (id) => document.getElementById(id);

export const on = (id, fn) => {
  const el = $(id);
  if (el) el.onclick = fn;
};

/** 所有可能来自报送者的文本在拼入 HTML 前都必须转义。 */
export const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (x) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[x],
  );

export const opts = (obj, label = "") =>
  (label ? `<option value="">${esc(label)}</option>` : "") +
  Object.entries(obj)
    .map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`)
    .join("");

const ICON_PATHS = {
  dashboard: "M3 17a10 10 0 1 1 18 0H3z M12 14l5-6M6 12h1M12 6v1M17 12h1",
  db: "M4 6a8 3 0 1 0 16 0a8 3 0 1 0-16 0v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0",
  search: "M18 10.5a7.5 7.5 0 1 1-15 0a7.5 7.5 0 1 1 15 0ZM16 16l5 5",
  down: "m6 9 6 6 6-6",
  next: "m9 6 6 6-6 6",
  prev: "m15 6-6 6 6 6",
  close: "m5 5 14 14M5 19 19 5",
  plus: "M12 4v16M4 12h16",
  menu: "M3 5h18M3 12h18M3 19h18",
  help: "M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0ZM9 9a3 3 0 1 1 4 3q-1 .5-1 2M12 17v.3",
  user: "M16 8a4 4 0 1 1-8 0a4 4 0 1 1 8 0ZM4 21a8 7 0 0 1 16 0",
  screen: "M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6",
  code: "m7 6-6 6 6 6M17 6l6 6-6 6M14 3l-4 18",
  log: "M5 3h14v18H5zM9 8h6M9 12h6M9 16h3",
  list: "M3 4h18v16H3zM3 9h18M3 14h18M9 9v11",
  upload: "M12 16V3m-5 5 5-5 5 5M4 14v6h16v-6",
  export: "M12 3v13m-5-5 5 5 5-5M4 16v5h16v-5",
  pin: "M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
  file: "M5 2h9l5 5v15H5zM14 2v6h5M9 12h6M9 16h5",
  filter: "M3 5h18M6 12h12M9 19h6",
  layout: "M3 4h18v16H3zM9 4v16M9 10h12",
  panel: "M3 4h18v16H3zM15 4v16",
  info: "M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0ZM12 11v6M12 7v.4",
  copy: "M9 9h12v12H9zM15 6V3H3v12h3",
  image: "M3 4h18v16H3zM3 17l7-7 5 5 2-2 4 4M16 8h.5",
  audio:
    "M9 17V5l11-2v13M9 17a3.5 3 0 1 1-7 0a3.5 3 0 1 1 7 0M20 16a3.5 3 0 1 1-7 0a3.5 3 0 1 1 7 0",
  video: "M3 6h12v12H3zM15 10l6-4v12l-6-4",
  right: "M4 12h16m-6-6 6 6-6 6",
  calendar: "M3 5h18v16H3zM7 3v4M17 3v4M3 10h18",
  refresh: "M20 10a8 8 0 1 0-2 8M20 4v6h-6",
  map: "M2 5l7-3 6 3 7-3v17l-7 3-6-3-7 3ZM9 2v17M15 5v17",
  wave: "M2 12h5l3-9 4 18 3-9h5",
  person: "M15 7a3 3 0 1 1-6 0 3 3 0 0 1 6 0ZM5 20a7 7 0 0 1 14 0M19 10h4m-2-2v4",
  house: "M2 11l10-9 10 9M5 10v11h14V10M10 21v-7h4v7",
  energy: "M14 2L4 14h7l-1 8 10-13h-7Z",
  mountain: "M2 20L9 6l4 8 4-12 6 18ZM6 13l3 2 3-3",
};

export const icon = (name, size = 18) =>
  `<svg width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="${ICON_PATHS[name] || ""}"/></svg>`;

export function initIcons() {
  document
    .querySelectorAll("[data-icon]")
    .forEach((el) => el.insertAdjacentHTML("afterbegin", icon(el.dataset.icon)));
}

export const COLS = [
  "震情发生时间",
  "地理位置",
  "数据来源",
  "灾情类别",
  "子类 / 指标",
  "指标数据",
  "载体",
  "操作",
];
export const COL_WIDTHS = [107, 150, 158, 119, 117, 102, 77, 59];
export const COLORS = ["#0052d9", "#f58b39", "#29a5f5", "#07b592", "#8c65e9"];
export const TAGS = ["#0052d9", "#b75309", "#096ec7", "#00816c", "#7241c9"];
export const CARRIER_ICONS = ["file", "image", "audio", "video", "file"];
export const CAT_ICONS = ["list", "wave", "person", "house", "energy", "mountain"];
export const EXAMPLE_CODE = "632626200206202105220204001010302001";

/** 跨视图共享的单一状态容器，避免隐式全局变量。 */
export const state = {
  cfg: null,
  page: 1,
  size: 10,
  filter: "",
  view: "home",
  last: null,
  serial: 0,
  panelOpen: innerWidth >= 1200,
  hiddenCols: new Set(),
};

export const form = () => $("filters");
export const field = (name) => form().elements.namedItem(name);
export const small = () => innerWidth <= 960;

export function dismiss() {
  document.body.classList.remove("open");
  $("mask").hidden = true;
}
