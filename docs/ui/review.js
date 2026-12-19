import { $, esc, initIcons, dismiss, small, state as ui } from "/static/js/state.js";
import { download } from "/static/js/api.js";
import { renderMap, fit } from "./map.js";

import { renderCharts, plot } from "/static/js/charts.js";
import { renderCategories, renderChips, renderTable } from "/static/js/table.js";
let sequence = 0;
let detailSequence = 0;
let data;
let query = "";
let selected;
let cfg;
let exporting = false;

async function get(path, csv = false) {
  const res = await fetch("/api/" + path);
  if ([401, 403].includes(res.status)) throw new Error("denied");
  if (!res.ok) throw new Error("error");
  if (!csv) return res.json();
  if (!/^text\/csv\b/i.test(res.headers.get("content-type"))) throw new Error("format");
  return res.blob();
}

function filters() {
  return new URLSearchParams([...new FormData($("filters"))].filter(([, value]) => value)).toString();
}

function updateExport() {
  const changed = query !== filters();
  $("export").disabled = !data || changed || exporting;
  $("export").title = changed ? "筛选条件已更改，请先查询" : "仅导出已查询的数据";
}

async function exportCsv() {
  const request = sequence;
  exporting = true;
  updateExport();
  try {
    const csv = await get("export?" + query, true);
    if (request !== sequence || query !== filters()) return;
    const url = URL.createObjectURL(csv);
    download(url, "reports.csv");
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (error) {
    if (request === sequence) dialog("导出失败",
      error.message === "denied" ? "没有导出权限，请联系管理员。" : "无法下载报送记录，请稍后重试。");
  } finally {
    exporting = false;
    updateExport();
  }
}

function info(rows) {
  return `<dl>${rows.map(([label, value]) => `<dt>${label}</dt><dd>${esc(value ?? "未提供")}</dd>`).join("")}</dl>`;
}

async function select(id) {
  selected = id;
  const request = ++detailSequence;
  for (const row of $("list").rows) row.classList.toggle("active", row.dataset.row === id);
  $("detail").textContent = "正在读取详情…";
  try {
    const r = await get("reports/" + encodeURIComponent(id));
    if (request !== detailSequence) return;
    const geo = $("scenario").value !== "unlocated" && r.geo;
    const segments = [id.slice(0, 12), id.slice(12, 26), id.slice(26, 29), id[29], id.slice(30)];
    const file = "/api/files/" + encodeURIComponent(id);
    const preview = {
      1: `<img alt="测试图片" src="${file}">`,
      2: `<audio controls src="${file}"></audio>`,
      3: `<video controls src="${file}"></video>`,
    }[r.carrier] || "";
    $("detail").innerHTML = `
      <p class="eyebrow">${esc(r.kind)}　/　${esc(r.form)}</p>
      <h3>${esc(r.metric)}</h3>
      <p class="description">${esc(r.desc || "无附加说明")}</p>
      ${preview}
      <h4>一体化编码</h4>
      <div class="code">${segments.map((s) => `<code>${esc(s)}</code>`).join("")}</div>
      ${info([["发生时间", r.occurred], ["报送地区", r.location], ["分类", r.subtype],
        ["来源码", r.source + " · " + r.origin], ["原始出处", "夹具未提供官方原文"],
        ["位置", geo ? `模拟坐标 ${geo.lon}°, ${geo.lat}°` : "无法定位 · 缺少坐标"]])}
      <button id="history" class="btn">版本与归档</button>`;
    const media = $("detail").querySelector("img, audio, video");
    if (media) media.onerror = () => media.replaceWith("附件加载失败，请重新选择该条报送。");
    $("history").onclick = () => dialog("版本与归档",
      "<p>原型仅保存当前记录。历史版本、有效期、归档原因和可执行操作待服务端提供。</p>");
  } catch (error) {
    if (request === detailSequence) $("detail").textContent =
      error.message === "denied" ? "没有查看详情的权限" : "详情读取失败，请重新选择。";
  }
}

function show(view) {
  dismiss();
  ui.view = view;
  render();
  window.scrollTo(0, 0);
}

function render() {
  const mapView = ui.view === "map";
  const details = ui.view === "data";
  document.body.dataset.view = ui.view;
  for (const button of document.querySelectorAll("nav [data-view]")) {
    const active = button.dataset.view === ui.view;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
  }
  if (!data) return;
  $("workspace").hidden = false;
  $("message").hidden = true;
  $("summary").hidden = $("charts").hidden = details;
  $("grid").hidden = $("pager").hidden = $("toMap").hidden = mapView;
  $("spatial").hidden = !mapView;
  $("inspector").hidden = !details;
  $("heading").textContent = mapView ? "灾情地图" : "灾情明细";
  $("count").textContent = data.summary.total + " 条";
  ui.filter = query;
  ui.last = data;
  renderChips();
  renderCharts(data);
  if (mapView) {
    plot();
    const points = $("scenario").value === "unlocated" ? [] : data.points;
    const mapped = points.filter((p) => Number.isFinite(p.lat) && Number.isFinite(p.lon))
      .reduce((total, p) => total + p.n, 0);
    $("precision").textContent = `模拟坐标 · 数字为报送数，位置不代表震中 · 缺少坐标 ${data.summary.total - mapped} 条`;
    renderMap(points, (id) => {
      for (const field of $("filters").elements) if (field.name) field.value = "";
      $("q").value = id;
      ui.view = "data";
      window.scrollTo(0, 0);
      load();
    });
  } else {
    renderTable(data, (next) => load(next, query));
    if (details) select(selected ?? data.items[0].id);
  }
}

function message(title, hint) {
  $("message").hidden = false;
  $("message").innerHTML = `<h2>${title}</h2><p>${hint}</p>`;
  $("status").textContent = title;
  if (data || title === "正在读取数据…" || !ui.cfg) return;
  const reset = document.createElement("button");
  reset.className = "btn";
  reset.textContent = "重置筛选";
  reset.onclick = () => $("filters").reset();
  $("message").append(reset);
}

async function load(next = 1, filter = null) {
  const request = ++sequence;
  ++detailSequence;
  data = null;
  selected = null;
  $("detail").replaceChildren();
  $("workspace").hidden = true;
  updateExport();
  const state = $("scenario").value;
  $("log").disabled = $("new").disabled = $("import").disabled = state === "denied";
  message("正在读取数据…", "正在加载当前查询范围内的报送。");
  if (state === "loading") return;
  if (state === "denied") return message("没有访问权限", "请联系管理员核对账号权限。");
  if (state === "error") return message("请求失败", "暂时无法读取报送，请刷新重试。");
  const current = filter ?? filters();
  try {
    const result = await get(`reports?map=1&size=${ui.size}&page=${next}&${current}`);
    if (request !== sequence) return;
    if (!current && $("province").length === 1) {
      for (const { label } of result.areas) $("province").add(new Option(label, label));
    }
    if (state === "empty" || !result.items.length) {
      return message("没有匹配的报送", "请调整查询条件，或重置筛选。");
    }
    ui.page = next;
    $("global").value = new URLSearchParams(current).get("q") || "";
    $("status").textContent = "服务在线";
    query = current;
    data = result;
    updateExport();
    render();
  } catch (error) {
    if (request !== sequence) return;
    const denied = error.message === "denied";
    $("log").disabled = $("new").disabled = $("import").disabled = denied;
    message(denied ? "没有访问权限" : "请求失败", "请检查授权与服务状态后刷新。");
  }
}

function dialog(title, content) {
  dismiss();
  $("stats").hidden = title !== "震情台 · 只读预览" || !data;
  $("modalTitle").textContent = title;
  $("modalBody").innerHTML = content;
  $("modal").showModal();
}

async function init() {
  render();
  initIcons();
  $("refresh").onclick = () => location.reload();
  try {
    cfg = await get("config");
    if (!cfg.demo) throw Error("demo");
  } catch {
    for (const el of document.querySelectorAll("button:not(#refresh), input, select")) el.disabled = true;
    message("无法载入演示环境", "请使用独立预览脚本启动。");
    return;
  }
  for (const [id, dictionary] of [["category", cfg.categories], ["carrier", cfg.carriers]]) {
    for (const [value, label] of Object.entries(dictionary)) $(id).add(new Option(label, value));
  }
  ui.cfg = cfg;
  renderCategories(() => load());
  for (const button of document.querySelectorAll("nav [data-view]")) {
    button.onclick = () => show(button.dataset.view);
    button.title = button.textContent;
  }
  $("mask").onclick = dismiss;
  $("fold").onclick = () => {
    if (small()) $("mask").hidden = !document.body.classList.toggle("open");
    else document.body.classList.toggle("fold");
  };
  window.addEventListener("resize", () => {
    if (small()) document.body.classList.remove("fold");
    else dismiss();
  });
  new ResizeObserver(() => { if (data) plot(); }).observe($("trend"));
  $("fullscreen").onclick = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await document.documentElement.requestFullscreen();
    } catch {
      dialog("全屏显示", "当前浏览器不允许进入全屏模式。");
    }
  };
  $("help").onclick = () => dialog("震情台 · 只读预览",
    "<p>当前数据仅供测试。点击趋势图日期或类别分布可筛选明细，地图数字表示同一位置的报送数。</p>" +
    "<p>统计沿用原型口径，地震事件数未经跨来源核实，不能用于实际灾情判断。</p>");
  $("global").onkeydown = (event) => {
    if (event.key !== "Enter") return;
    $("q").value = event.target.value;
    ui.view = "data";
    load();
  };
  $("toMap").onclick = () => show("map");
  $("showFilters").onclick = () => {
    $("filters").hidden = !$("filters").hidden;
    $("showFilters").setAttribute("aria-expanded", String(!$("filters").hidden));
  };
  $("chips").onclick = (event) => {
    const key = event.target.closest("[data-remove]")?.dataset.remove;
    if (!key) return;
    if (key === "all") return $("filters").reset();
    $("filters").elements.namedItem(key).value = "";
    load();
  };
  $("distribution").onclick = (event) => {
    const kind = event.target.closest("[data-kind]")?.dataset.kind;
    if (kind) {
      $("category").value = kind;
      load();
    }
  };
  $("trend").onclick = (event) => {
    const day = event.target.closest("[data-act]")?.dataset.act.slice(4);
    if (!day) return;
    const fields = $("filters").elements;
    fields.start.value = fields.end.value = day;
    load();
  };
  $("list").onclick = (event) => {
    const row = event.target.closest("[data-row]");
    if (!row) return;
    selected = row.dataset.row;
    if (ui.view !== "data") show("data");
    else select(selected);
    if (innerWidth < 1200) $("inspector").scrollIntoView({ block: "nearest" });
  };
  $("fit").onclick = fit;
  $("pager").onclick = (event) => {
    const next = event.target.closest("[data-page]")?.dataset.page;
    if (next) load(Number(next), query);
  };
  $("q").oninput = updateExport;
  $("q").onkeydown = (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      load();
    }
  };
  $("new").onclick = () => $("import").click();
  $("codec").onclick = () => dialog("编码工具 · 只读预览",
    "<p>36 位编码依次包含 12 位地理码、14 位时间码、3 位来源码、1 位载体码和 6 位灾情码。</p>" +
    "<p>选择一条灾情明细可查看分段。预览环境不提交编码请求。</p>");
  $("filters").onsubmit = (event) => { event.preventDefault(); load(); };
  $("filters").oninput = updateExport;
  $("filters").onreset = () => { $("scenario").value = "normal"; setTimeout(() => load(), 0); };
  $("scenario").onchange = () => { dismiss(); load(); };
  $("refresh").onclick = () => { $("scenario").value = "normal"; load(); };
  $("close").onclick = () => $("modal").close();
  $("import").onclick = () => dialog("数据导入 · 设计预览",
    "<h3>1　选择文件</h3><p>表格首两列为 id 和 description，36 位编码须为文本。媒体使用编码作为文件名主干。</p>" +
    "<h3>2　核对来源与权限</h3><p>需管理员授权，来源清单、单位和许可规则待确认。</p>" +
    "<h3>3　查看导入结果</h3><p>导入可选择整批回滚或遇错继续。请核对成功数、失败数和批次报告。此预览不提交数据。</p>");
  $("export").onclick = exportCsv;
  $("log").onclick = async () => {
    try {
      const rows = await get("audit");
      dialog("操作日志 · 原型审计", rows.length ? rows.map((r) =>
        info([["操作", r.action], ["数量", r.amount], ["时间", new Date(r.stamp * 1000).toLocaleString("zh-CN")]])
      ).join("") : "暂无操作");
    } catch (error) {
      dialog("操作日志", error.message === "denied" ? "没有查看权限" : "日志读取失败");
    }
  };
  await load();
}

init();
