/**
 * MSHD 2.0 前端主入口：视图切换、数据加载、事件绑定与定时刷新。
 */

import { api, download, installErrorBanner, isAuthBlocked, toast } from "./api.js";
import { plot, renderCharts } from "./charts.js";
import { createAtlas } from "./map.js";
import {
  bindModalClose,
  openAdd,
  openAudit,
  openCodecTool,
  openDetail,
  openHelp,
} from "./modals.js";
import {
  $,
  COLS,
  dismiss,
  field,
  form,
  icon,
  initIcons,
  on,
  opts,
  small,
  state,
} from "./state.js";
import { renderCategories, renderChips, renderTable } from "./table.js";

const callbacks = {
  onReload: () => load(),
  onReset: () => reset(),
};

const atlas = createAtlas({
  onOpenDetail: (id) => openDetail(id, callbacks),
});

function render(d) {
  state.last = d;
  $("count").textContent = d.summary.total + " 条";
  renderCharts(d);
  renderChips();
  renderTable(d, (nextPage) => load(nextPage));
  if (state.view === "map") atlas.show(d.points, state.filter);
}

function changeView(next) {
  dismiss();
  state.view = next;
  document.body.dataset.view = next;
  $("workspace").className = next === "home" ? "dashboard" : "data";
  $("records").className = next === "home" ? "card ledger" : "collection";
  for (const k of ["summary", "charts", "export"]) $(k).hidden = next !== "home";
  for (const k of ["grid", "pager", "toMap"]) $(k).hidden = next === "map";
  $("heading").textContent = next === "map" ? "灾情地图" : "灾情明细";
  $("geoView").hidden = next !== "map";
  $("heading").previousElementSibling.innerHTML = icon(next === "map" ? "map" : "db");
  $("options").hidden = next === "map";
  $("panel").hidden = next === "home";
  $("side").hidden = next !== "data" || !state.panelOpen || innerWidth < 1200;
  document
    .querySelectorAll("button[data-view]")
    .forEach((b) => b.classList.toggle("active", b.dataset.view === next));
  if (state.last) render(state.last);
  window.scrollTo(0, 0);
}

function showPanel(filters) {
  $("side").hidden = filters ? false : !$("side").hidden;
  if (state.view === "data" && innerWidth >= 1200) state.panelOpen = !$("side").hidden;
  if (filters) {
    $("filterPane").open = true;
    $("infoPane").open = false;
    $("filterPane").scrollIntoView({ block: "nearest" });
  }
}

async function load(next = state.page, params = state.filter) {
  const reqId = ++state.serial;
  try {
    const d = await api(`reports?map=1&size=${state.size}&page=${next}&${params}`);
    if (reqId !== state.serial) return;
    if (!d.items.length && next > 1) return load(1, params);
    state.page = next;
    state.filter = params;
    if (!params) {
      const select = field("province");
      const prev = select.value;
      select.innerHTML = opts(
        Object.fromEntries(d.areas.map((a) => [a.label, a.label])),
        "全部地区",
      );
      select.value = prev;
    }
    if (document.activeElement !== $("global")) {
      $("global").value = new URLSearchParams(state.filter).get("q") || "";
    }
    render(d);
    $("status").className = "";
    $("status").textContent = "服务在线";
    $("subtitle").textContent =
      (state.cfg.demo ? "模拟数据　·　" : "") +
      "更新于 " +
      new Date().toLocaleTimeString("zh-CN", { hour12: false }) +
      "　·　每 30 秒刷新";
  } catch (e) {
    if (reqId !== state.serial) return;
    $("status").className = "off";
    $("status").textContent = "刷新失败";
    throw e;
  }
}

function apply() {
  const qs = new URLSearchParams([...new FormData(form())].filter(([, v]) => v)).toString();
  return load(1, qs);
}

function reset() {
  HTMLFormElement.prototype.reset.call(form());
  field("category").value = "";
  $("q").value = "";
  return load(1, "");
}

function setup() {
  $("mode").textContent = state.cfg.demo ? "模拟数据" : "正式库";
  if (state.cfg.role === "viewer") {
    for (const id of ["new", "add", "audit"]) $(id).hidden = true;
  }
  renderCategories(apply);

  document.querySelectorAll("nav button").forEach((b) => {
    b.title = b.textContent;
    b.addEventListener("click", dismiss);
    if (b.dataset.view) b.onclick = () => changeView(b.dataset.view);
  });

  $("columns").innerHTML = COLS.slice(0, -1)
    .map((c, i) => `<label><input type="checkbox" checked value="${i}">${c}</label>`)
    .join("");
  $("columns").onchange = (e) => {
    const i = Number(e.target.value);
    if (e.target.checked) state.hiddenCols.delete(i);
    else state.hiddenCols.add(i);
    if (state.last) renderTable(state.last, (nextPage) => load(nextPage));
  };

  on("panel", () => showPanel(false));
  on("hideSide", () => showPanel(false));
  on("toMap", () => changeView("map"));
  on("showFilters", () => showPanel(true));
  on("new", () => openAdd("text", "", callbacks));
  on("add", () => openAdd("text", "", callbacks));
  on("translate", () => openCodecTool(false, callbacks));
  on("audit", () => openAudit(callbacks));
  on("help", openHelp);
  on("mask", dismiss);
  on("reset", reset);
  on("refresh", () => load());

  const exportRecords = async (format) => {
    const params = new URLSearchParams(state.filter);
    params.set("format", format);
    const url = URL.createObjectURL(await api("export?" + params, "GET", null, true));
    download(url, "MSHD." + format);
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  };
  on("export", () => exportRecords("xlsx"));
  on("xlsx", () => exportRecords("xlsx"));
  on("csv", () => exportRecords("csv"));

  on("fold", () => {
    if (small()) {
      $("side").hidden = true;
      $("mask").hidden = !document.body.classList.toggle("open");
    } else {
      document.body.classList.toggle("fold");
    }
  });

  window.addEventListener("resize", () => {
    if (small()) document.body.classList.remove("fold");
    else dismiss();
  });

  on("fullscreen", () =>
    document.fullscreenElement
      ? document.exitFullscreen()
      : document.documentElement.requestFullscreen(),
  );

  $("global").onkeydown = (e) => {
    if (e.key === "Enter") {
      $("q").value = e.target.value;
      changeView("data");
      apply();
    }
  };
  $("q").onkeydown = (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      apply();
    }
  };

  form().onsubmit = (e) => {
    e.preventDefault();
    apply().then(() => {
      if (state.view !== "data" || innerWidth < 1200) $("side").hidden = true;
    });
  };
  form().onchange = (e) => {
    if (e.target.tagName === "SELECT") apply();
  };

  on("distribution", (e) => {
    const b = e.target.closest("[data-kind]");
    if (b) {
      field("category").value = b.dataset.kind;
      apply();
    }
  });
  on("trend", (e) => {
    const g = e.target.closest("[data-act]");
    if (g) {
      field("start").value = field("end").value = g.dataset.act.slice(4);
      apply();
    }
  });
  on("chips", (e) => {
    const k = e.target.closest("button")?.dataset.remove;
    if (k === "all") return reset();
    if (k) {
      field(k).value = "";
      apply();
    }
  });
  on("list", (e) => {
    const r = e.target.closest("[data-row]");
    if (r) openDetail(r.dataset.row, callbacks);
  });
  on("pager", (e) => {
    if (e.target.dataset.page) load(Number(e.target.dataset.page));
  });

  const trendObserver = new ResizeObserver(() => {
    if (state.last && state.view === "home") plot();
  });
  trendObserver.observe($("trend"));

  changeView("home");
}

async function init() {
  initIcons();
  bindModalClose();
  installErrorBanner();
  try {
    state.cfg = await api("config");
  } catch (e) {
    $("status").textContent = "连接失败";
    $("status").classList.add("off");
    toast(e?.message || "无法连接服务");
    return;
  }
  setup();
  field("carrier").innerHTML = opts(state.cfg.carriers, "全部载体");
  field("source").innerHTML = opts(state.cfg.sources, "全部来源");
  $("retention").textContent = "数据保留 " + state.cfg.days + " 天";
  await reset();
  setInterval(() => {
    if (!document.hidden && !$("modal").open && !isAuthBlocked()) load();
  }, 30000);
}

init();
