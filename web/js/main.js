import { api, download, installErrorBanner, isAuthBlocked, toast } from "./api.js";
import { initLibrary, openLibrary, closeLibrary, refreshLibrary } from "./library.js";
import { renderCharts } from "./charts.js";
import { renderAnalytics } from "./analytics.js";
import { createAtlas } from "./map.js";
import {
  bindModalClose,
  openAdd,
  openAudit,
  openBatches,
  openCodecTool,
  openDetail,
  openHelp,
} from "./modals.js";
import { $, COLS, dismiss, field, form, initIcons, on, opts, small, state } from "./state.js";
import { renderCategories, renderChips, renderTable } from "./table.js";

const callbacks = { onReload: () => load(), onReset: reset };
const detail = (id) => openDetail(id, callbacks);
const atlas = createAtlas({
  onOpenDetail: detail,
  onRegion: () => changeView("map"),
  onSearch: (region) => {
    $("q").value = region;
    changeView("data");
    apply();
  },
});
const isMap = () => ["home", "map"].includes(state.view);
const docked = () => state.view === "data" && innerWidth >= 1200;

let pendingLoad = false;
function render(d) {
  state.last = d;
  const count = d.summary.total + " 条";
  if ($("count").textContent !== count) $("count").textContent = count;
  renderChips();
  renderCharts(d);
  if (state.view === "analysis") renderAnalytics(d, { filterBy, openDetail: detail });
  if (!$("management").hidden) renderTable(d, (next) => load(next));
  if (isMap()) atlas.show(d.points, state.filter);
}

function changeView(next) {
  closeLibrary();
  dismiss();
  state.view = next;
  document.body.dataset.view = next;
  document.body.classList.remove("collapsed");
  $("rail").hidden = next === "analysis" && !small();
  $("geoView").hidden = !isMap();
  $("records").hidden = next === "map";
  $("analysis").hidden = next !== "analysis";
  $("management").hidden = next === "analysis";
  $("heading").textContent =
    { home: "报送明细", data: "灾情资料", analysis: "数据分析" }[next] || "";
  $("toMap").hidden = next === "analysis";
  $("panel").hidden = next === "home";
  $("options").hidden = next === "analysis" || next === "map" || innerWidth <= 740;
  setPanel(!docked() || !state.panelOpen);
  $(isMap() ? "mapQuery" : "tableQuery").append($("query"));
  if (isMap()) $("query").append($("chips"));
  else $("records").querySelector(".pageTop").after($("chips"));
  $("new").hidden = state.cfg.role === "viewer" || next !== "map";
  $("add").hidden = state.cfg.role === "viewer" || next === "map";
  $("layerMenu").hidden = true;
  $("layers").setAttribute("aria-expanded", "false");
  for (const b of document.querySelectorAll("nav [data-view]")) {
    if (b.dataset.view === next) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  }
  if (state.last) render(state.last);
  document.querySelector(".railBody").scrollTop = 0;
  window.scrollTo(0, 0);
}

let panelTrigger;
function setPanel(hidden) {
  $("side").hidden = hidden;
  for (const id of ["panel", "showFilters"]) $(id).setAttribute("aria-expanded", String(!hidden));
}

function showPanel(filters = false) {
  dismiss();
  const opening = filters || $("side").hidden;
  if (opening) panelTrigger = filters ? $("showFilters") : $("panel");
  setPanel(!opening);
  if (docked()) state.panelOpen = !$("side").hidden;
  if (filters) {
    $("filterPane").open = true;
    $("infoPane").open = false;
    $("filterPane").scrollIntoView({ block: "nearest" });
  }
  $("mask").hidden = docked() || $("side").hidden;
  if (opening && !docked()) $("hideSide").focus({ preventScroll: true });
  if (!opening && panelTrigger?.offsetWidth) panelTrigger.focus({ preventScroll: true });
}

async function load(next = state.page, params = state.filter) {
  const req = ++state.serial;
  pendingLoad = true;
  // 快速响应不闪烁；较慢时保留原有结果并显示忙碌状态。
  const busy = setTimeout(() => {
    if (req === state.serial) $("refresh").setAttribute("aria-busy", "true");
  }, 180);
  try {
    const d = await api(`reports?map=1&size=${state.size}&page=${next}&${params}`);
    if (req !== state.serial) return;
    if (!d.items.length && next > 1) return load(1, params);
    const changed =
      params !== state.filter || !state.last || JSON.stringify(d) !== JSON.stringify(state.last);
    state.page = next;
    state.filter = params;
    if (!params && changed) {
      const select = field("province");
      const prev = select.value;
      select.innerHTML = opts(
        Object.fromEntries(d.areas.map((a) => [a.label, a.label])),
        "全部地区",
      );
      select.value = prev;
    }
    if (changed) render(d);
    if (!$("library").hidden) refreshLibrary();
    $("status").textContent = "服务在线";
    $("subtitle").textContent =
      "刷新于 " + new Date().toLocaleTimeString("zh-CN", { hour12: false }) + " · 每 30 秒刷新";
    $("mode").classList.remove("off");
    $("mode").textContent = state.cfg.demo ? "模拟数据" : "正式库";
    $("mode").title = $("status").textContent + " · " + $("subtitle").textContent;
    return true;
  } catch (e) {
    if (req !== state.serial) return;
    $("status").textContent = "刷新失败";
    $("mode").classList.add("off");
    $("mode").textContent = state.cfg.demo ? "模拟数据 · 刷新失败" : "刷新失败";
    throw e;
  } finally {
    clearTimeout(busy);
    if (req === state.serial) {
      pendingLoad = false;
      $("refresh").removeAttribute("aria-busy");
    }
  }
}
function apply() {
  const qs = new URLSearchParams([...new FormData(form())].filter(([, v]) => v)).toString();
  return load(1, qs);
}
function filterBy(params) {
  for (const [key, value] of Object.entries(params)) field(key).value = value;
  return apply();
}
function reset() {
  HTMLFormElement.prototype.reset.call(form());
  field("category").value = "";
  $("q").value = "";
  return load(1, "");
}

function setup() {
  if (state.cfg.role === "viewer") {
    $("batches").hidden = $("audit").hidden = true;
  }
  initLibrary((id, status) => openDetail(id, { ...callbacks, status }));
  const browse = () => { changeView("data"); openLibrary(); };
  on("allMaterials", browse);
  on("manageReports", () => changeView("data"));
  renderCategories(apply);
  document
    .querySelectorAll("nav [data-view]")
    .forEach((b) => (b.onclick = b.dataset.view === "data" ? browse : () => changeView(b.dataset.view)));
  document
    .querySelectorAll("button[aria-label]")
    .forEach((b) => (b.title = b.getAttribute("aria-label")));
  $("columns").innerHTML = COLS.slice(0, -1)
    .map((c, i) => `<label><input type="checkbox" checked value="${i}">${c}</label>`)
    .join("");
  $("columns").onchange = (e) => {
    const i = Number(e.target.value);
    if (e.target.checked) state.hiddenCols.delete(i);
    else state.hiddenCols.add(i);
    if (state.last) renderTable(state.last, (next) => load(next));
  };
  $("kinds").addEventListener("click", (e) => {
    if (e.target.closest("button[data-cat]") && isMap()) window.scrollTo(0, 0);
  });
  on("backHome", () => changeView("home"));
  on("brand", () => changeView("home"));
  on("browseRegions", () => changeView("map"));
  on("allReports", () => {
    changeView("data");
    reset();
  });
  on("toMap", () => changeView("home"));
  on("panel", () => showPanel());
  on("hideSide", () => showPanel());
  on("showFilters", () => showPanel(true));
  on("new", () => openAdd("text", "", callbacks));
  on("add", () => openAdd("text", "", callbacks));
  on("translate", () => openCodecTool(false, callbacks));
  on("batches", () => openBatches());
  on("audit", () => openAudit(callbacks));
  on("help", openHelp);
  on("csv", () => $("export").click());
  on("xlsx", () => $("exportExcel").click());
  on("reset", reset);
  on("refresh", async () => {
    if (await load()) toast("已刷新当前结果");
  });
  const exportRecords = async (format) => {
    const params = new URLSearchParams(state.filter);
    params.set("format", format);
    const url = URL.createObjectURL(await api("export?" + params, "GET", null, true));
    download(url, "MSHD." + format);
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  };
  on("export", () => exportRecords("csv"));
  on("exportExcel", () => exportRecords("xlsx"));
  on("mask", () => {
    if (!$("side").hidden) showPanel();
    else dismiss();
  });
  on("fold", () => {
    setPanel(true);
    $("rail").hidden = false;
    $("mask").hidden = !document.body.classList.toggle("open");
  });
  for (const id of ["collapse", "hideArchive", "expand"])
    on(id, () => document.body.classList.toggle("collapsed"));
  // 软键盘只改变高度时，不打断用户正在填写的筛选条件。
  let lastWidth = innerWidth;
  window.addEventListener("resize", () => {
    if (lastWidth === innerWidth) return;
    if (lastWidth <= 740 !== innerWidth <= 740) {
      $("options").hidden = ["map", "analysis"].includes(state.view) || innerWidth <= 740;
      if (state.last && !$("management").hidden) renderTable(state.last, (next) => load(next));
    }
    lastWidth = innerWidth;
    dismiss();
    setPanel(!docked() || !state.panelOpen);
    $("rail").hidden = state.view === "analysis" && !small();
    if (small()) document.body.classList.remove("collapsed");
  });
  on("fullscreen", () =>
    document.fullscreenElement
      ? document.exitFullscreen()
      : document.documentElement.requestFullscreen(),
  );
  document.addEventListener("keydown", (e) => {
    if ($("preview").open) return;
    if (!$("library").hidden && !$("modal").open) {
      if (e.key === "/" && e.target.tagName !== "INPUT") {
        e.preventDefault();
        $("libFilters").elements["lib-q"].focus();
      }
      return;
    }
    if ($("modal").open || e.defaultPrevented) return;
    if (e.key === "Escape") {
      if (!$("side").hidden && !docked()) showPanel();
      dismiss();
      $("layerMenu").hidden = true;
      $("layers").setAttribute("aria-expanded", "false");
    }
    if (
      e.key === "/" &&
      !e.ctrlKey &&
      !e.metaKey &&
      !e.altKey &&
      !e.target.matches("input,textarea,select")
    ) {
      e.preventDefault();
      if (isMap()) window.scrollTo(0, 0);
      $("q").focus();
      $("q").select();
    }
  });
  $("q").onkeydown = (e) => {
    if (e.key === "Enter" && !e.isComposing) {
      e.preventDefault();
      apply();
    }
  };
  $("q").addEventListener("search", () => {
    if (!$("q").value) apply();
  });
  form().onsubmit = (e) => {
    e.preventDefault();
    apply().then(() => {
      if (!docked() && !$("side").hidden) showPanel();
    });
  };
  form().onchange = (e) => {
    if (e.target.tagName === "SELECT") apply();
  };
  on("carriers", (e) => {
    const b = e.target.closest("[data-carrier]");
    if (b) filterBy({ carrier: b.dataset.carrier });
  });
  function expandTrend(expanded) {
    $("trend").hidden = !expanded;
    $("toggleTrend").setAttribute("aria-expanded", String(expanded));
  }
  const compact = matchMedia("(max-width: 500px)");
  expandTrend(!compact.matches);
  compact.addEventListener("change", () => expandTrend(!compact.matches));
  on("toggleTrend", () => {
    expandTrend($("trend").hidden);
    atlas.refit();
  });
  on("trend", (e) => {
    const day = e.target.closest("[data-day]")?.dataset.day;
    if (day) filterBy({ start: day, end: day });
  });
  on("chips", (e) => {
    const k = e.target.closest("button")?.dataset.remove;
    if (k === "all") return reset();
    if (k) filterBy({ [k]: "" });
  });
  on("list", (e) => {
    const r = e.target.closest("[data-row]");
    if (r) {
      // 鼠标点整行时，也让原生对话框记住具体的返回位置。
      r.querySelector("[data-id]").focus({ preventScroll: true });
      detail(r.dataset.row);
    }
  });
  on("pager", (e) => {
    if (e.target.dataset.page) load(Number(e.target.dataset.page));
  });
  changeView("home");
}

async function init() {
  initIcons();
  bindModalClose();
  installErrorBanner();
  try {
    state.cfg = await api("config");
  } catch (e) {
    $("mode").textContent = "连接失败";
    $("mode").classList.add("off");
    $("refresh").onclick = () => location.reload();
    toast(e.message || "无法连接服务");
    return;
  }
  setup();
  field("carrier").innerHTML = opts(state.cfg.carriers, "全部载体");
  field("source").innerHTML = opts(state.cfg.sources, "全部来源");
  $("retention").textContent = "数据保留 " + state.cfg.days + " 天";
  await reset();
  if (location.hash === "#data") document.querySelector('nav [data-view="data"]').click();
  setInterval(() => {
    if (!document.hidden && !$("modal").open && !isAuthBlocked() && !pendingLoad) load();
  }, 30000);
}
init();
