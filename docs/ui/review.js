import { $, esc, icon } from "/static/js/state.js";
import { download } from "/static/js/api.js";
import { renderMap, fit } from "./map.js";

const limit = 10;
let sequence = 0;
let detailSequence = 0;
let page = 1;
let view = "manage";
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

function metrics() {
  const { summary, points } = data;
  const grouped = $("scenario").value === "unlocated" ? [] : points;
  const mapped = grouped.filter((p) => Number.isFinite(p.lon) && Number.isFinite(p.lat))
    .reduce((n, p) => n + p.n, 0);
  $("totals").innerHTML = [
    ["db", "报送记录", summary.total, "条"],
    ["map", "覆盖省级区域", summary.provinces, "个"],
    ["file", "含附件记录", summary.files, "条"],
    ["pin", "缺少坐标", summary.total - mapped, "条"],
  ].map(([symbol, name, value, unit]) =>
    `<div>${icon(symbol, 24)}<span>${name}</span><strong>${esc(value)}</strong>${unit}</div>`
  ).join("");
  $("precision").textContent = "模拟坐标 · 数字为报送条数，位置不代表震中";
  $("breakdown").innerHTML = data.kinds.map(({ label, n }) =>
    `<div><span>${esc(label)}</span><meter min="0" max="${summary.total}" value="${n}"></meter><b>${n}</b></div>`
  ).join("");
  const max = Math.max(...data.days.map((d) => d.n), 1);
  $("series").innerHTML = data.days.map(({ label, n }) =>
    `<div title="${esc(label)} · ${n} 条"><b>${n}</b><i style="height:${n / max * 73}%"></i><small>${esc(label.slice(5))}</small></div>`
  ).join("");
}

function info(rows) {
  return `<dl>${rows.map(([label, value]) => `<dt>${label}</dt><dd>${esc(value ?? "未提供")}</dd>`).join("")}</dl>`;
}

async function select(id) {
  selected = id;
  const request = ++detailSequence;
  for (const row of $("rows").rows) row.classList.toggle("active", row.dataset.id === id);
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
      <button id="history" class="wide">版本与归档</button>`;
    const media = $("detail").querySelector("img, audio, video");
    if (media) media.onerror = () => media.replaceWith("附件加载失败，请重新选择该条报送。");
    $("history").onclick = () => dialog("版本与归档",
      "<p>原型仅保存当前记录。历史版本、有效期、归档原因和可执行操作待服务端提供。</p>");
  } catch (error) {
    if (request === detailSequence) $("detail").textContent =
      error.message === "denied" ? "没有查看详情的权限" : "详情读取失败，请重新选择。";
  }
}

function table() {
  $("count").textContent = data.summary.total + " 条";
  $("rows").innerHTML = data.items.map((r) =>
    `<tr data-id="${esc(r.id)}">
      <td>${esc(r.occurred.slice(0, 10))}<small>${esc(r.occurred.slice(11))}</small></td>
      <td title="${esc(r.location)}">${esc(r.location.split(" ").slice(0, 3).join(" "))}</td>
      <td><span class="tag c${esc(r.category)}">${esc(r.kind)}</span></td>
      <td>${esc(r.metric)}</td><td>${esc(r.origin)}</td><td>${esc(r.form)}</td>
      <td><button class="link" aria-label="查看 ${esc(r.id)}">查看</button></td></tr>`
  ).join("");
  const from = (page - 1) * limit + 1;
  const pages = Math.ceil(data.summary.total / limit);
  $("range").textContent = `第 ${from}–${from + data.items.length - 1} 条，共 ${data.summary.total} 条`;
  $("page").textContent = `${page} / ${pages}`;
  $("previous").disabled = page === 1;
  $("next").disabled = page === pages;
  select(selected ?? data.items[0].id);
}

function message(title, hint) {
  $("message").hidden = false;
  $("message").innerHTML = `<h2>${title}</h2><p>${hint}</p>`;
}

function render() {
  const dark = view === "situation";
  document.body.classList.toggle("dark", dark);
  $("heading").textContent = dark ? "综合态势" : "灾情报送记录";
  $("subtitle").textContent = dark ? "按当前筛选统计报送条数，未合并跨来源事件。" : "查看一体化编码、报送来源与原始附件。";
  $("records").hidden = dark;
  $("dashboard").hidden = !dark;
  for (const id of ["manage", "situation"]) $(id).setAttribute("aria-pressed", String(id === view));
  if (!data) return;
  $("workspace").hidden = false;
  $("message").hidden = true;
  if (dark) {
    ++detailSequence;
    $("detail").replaceChildren();
    metrics();
    renderMap($("scenario").value === "unlocated" ? [] : data.points, (id) => {
      view = "manage";
      for (const field of ["province", "carrier", "category"]) $(field).value = "";
      $("q").value = id;
      load();
      render();
    });
  } else {
    table();
  }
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
  $("log").disabled = $("import").disabled = state === "denied";
  message("正在读取数据…", "正在加载当前查询范围内的报送。");
  if (state === "loading") return;
  if (state === "denied") return message("没有访问权限", "请联系管理员核对账号权限。");
  if (state === "error") return message("请求失败", "暂时无法读取报送，请刷新重试。");
  const current = filter ?? filters();
  try {
    const result = await get(`reports?map=1&size=${limit}&page=${next}&${current}`);
    if (request !== sequence) return;
    if (!current && $("province").length === 1) {
      for (const { label } of result.areas) $("province").add(new Option(label, label));
    }
    if (state === "empty" || !result.items.length) {
      return message("没有匹配的报送", "请调整查询条件，或重置筛选。");
    }
    page = next;
    query = current;
    data = result;
    updateExport();
    render();
  } catch (error) {
    if (request !== sequence) return;
    const denied = error.message === "denied";
    $("log").disabled = $("import").disabled = denied;
    message(denied ? "没有访问权限" : "请求失败", "请检查授权与服务状态后刷新。");
  }
}

function dialog(title, content) {
  $("modalTitle").textContent = title;
  $("modalBody").innerHTML = content;
  $("modal").showModal();
}

async function init() {
  render();
  for (const el of document.querySelectorAll("[data-symbol]")) el.insertAdjacentHTML("afterbegin", icon(el.dataset.symbol));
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
  for (const id of ["manage", "situation"]) $(id).onclick = () => { view = id; render(); };
  $("rows").onclick = (event) => {
    const row = event.target.closest("[data-id]");
    if (row) select(row.dataset.id);
  };
  $("fit").onclick = fit;
  $("previous").onclick = () => load(page - 1, query);
  $("next").onclick = () => load(page + 1, query);
  $("filters").onsubmit = (event) => { event.preventDefault(); load(); };
  $("filters").oninput = updateExport;
  $("filters").onreset = () => { $("scenario").value = "normal"; setTimeout(() => load(), 0); };
  $("scenario").onchange = () => load();
  $("refresh").onclick = () => { $("scenario").value = "normal"; load(); };
  $("close").onclick = () => $("modal").close();
  $("import").onclick = () => dialog("数据导入 · 设计预览",
    "<h3>1　选择文件</h3><p>表格首两列为 id 和 description，36 位编码须为文本。媒体使用编码作为文件名主干。</p>" +
    "<h3>2　核对来源与权限</h3><p>需管理员授权，来源清单、单位和许可规则待确认。</p>" +
    "<h3>3　查看导入结果</h3><p>原型按整批回滚。批次号、错误行、成功与失败数量及报告重试入口待契约评审。</p>");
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
