import { api, toast } from "./api.js";
import { $, esc, state } from "./state.js";

const kinds = ["文字", "图片", "音频", "视频", "地震目录", "灾损观察", "网页", "图件", "论文", "缩略图"];
const states = { active: "有效", archived: "归档", expired: "失效" };
const pictures = ["图片", "图件", "缩略图"];
let kind = "", page = 1, request = 0, previewId = 0, previewUrl, openReport;
let params = new URLSearchParams();

function clearPreview() {
  ++previewId;
  $("previewBody").replaceChildren();
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
}

async function preview(r) {
  if (r.stage === "已编码") return openReport(r.uid, r.status);
  clearPreview();
  const serial = previewId;
  const m = r.metadata;
  const fields = [
    ["资料范围", r.event + " · " + r.kind], ["资料状态", r.stage], ["资料编号", r.uid],
    ["统计地区", m.area_as_reported], ["原始指标", m.metric],
    ["原始值", m.value_as_reported && m.value_as_reported + " " + m.unit_as_reported],
    ["统计截至", m.observation_id && (m.as_of_local || m.relative_cutoff || "原文未标明")],
    ["报告日期", m.report_date], ["发布时间", m.publication_time_as_reported || m.publication_date],
    ["待标准化原因", m.reason], ["震发时间 UTC", m.time],
    ["纬度、经度", m.latitude && m.latitude + ", " + m.longitude],
    ["深度", m.depth && m.depth + " km"], ["震级", m.mag && m.mag + " " + m.magType],
    ["分辨率", m.size], ["使用条件", m.rights], ["来源", m.attribution || new URL(r.url).hostname],
    ["原件 SHA-256", r.digest],
  ];
  $("fileTitle").textContent = r.title;
  const body = $("previewBody");
  body.innerHTML = `<div id="fileView"></div><dl>${fields.filter(([,v]) => v).map(([k,v]) =>
    `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("")}</dl>
    <a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">查看原始发布页 ↗</a>`;
  $("preview").showModal();
  body.scrollTop = 0;
  if (!["网页", "音频", "视频", "论文", ...pictures].includes(r.kind)) return;
  const view = $("fileView");
  view.textContent = "读取中…";
  try {
    const html = r.kind === "网页";
    const file = await api("library/file/" + r.digest, "GET", null, !html);
    if (serial !== previewId) return;
    if (html) {
      view.textContent = file.text;
      return;
    }
    previewUrl = URL.createObjectURL(file);
    const tag = pictures.includes(r.kind) ? "img" : { 视频: "video", 音频: "audio", 论文: "a" }[r.kind];
    const el = document.createElement(tag);
    if (tag === "a") {
      el.textContent = "打开入库论文 PDF ↗";
      el.href = previewUrl;
      el.target = "_blank";
      el.rel = "noopener";
    } else {
      el.controls = true;
      el.alt = r.title;
      el.src = previewUrl;
      el.onerror = () => { view.textContent = "浏览器无法预览此文件"; };
    }
    view.replaceChildren(el);
  } catch (e) {
    view.textContent = e.message;
  }
}

function render(data) {
  const counts = data.counts;
  const sum = Object.values(counts).reduce((a,b) => a + b, 0);
  $("libTotal").textContent = "已入库 " + sum + " 项";
  const types = [...new Set(["", ...kinds, ...Object.keys(counts)])];
  $("libKinds").innerHTML = types.filter((k) => !k || counts[k]).map((k) =>
    `<button type="button" data-type="${esc(k)}" aria-pressed="${k === kind}">${esc(k === "灾损观察" ? "未编码灾损" : k || "全部")} <b>${k ? counts[k] : sum}</b></button>`).join("");
  $("libInfo").textContent = "匹配 " + data.total + " 项 · 类型数字为全库数量。只有已编码报送计入灾情统计，报送类别和生命周期仅适用于该类记录。";
  const pages = Math.ceil(data.total / data.size);
  $("libPrev").disabled = page === 1;
  $("libNext").disabled = page >= pages;
  $("libPage").textContent = pages ? page + " / " + pages : "无结果";
  $("libRows").replaceChildren(...data.items.map((r) => {
    const row = document.createElement("button");
    const m = r.metadata;
    const source = r.location || m.attribution || (r.url ? new URL(r.url).hostname : r.category);
    const title = r.title || r.location || r.uid;
    row.innerHTML = `<span class="libKind">${esc(r.kind)}</span>
      <span class="libTitle"><b>${esc(title)}</b><small>${esc(source)} · ${esc(m.time || m.as_of_local || m.size || r.occurred || r.uid)}</small></span>
      <span>${esc(r.event || "未关联")}</span>
      <span class="libStatus">${esc(r.stage)}${r.status ? " · " + esc(states[r.status]) : ""}</span>
      <span class="libAction">${r.status ? "详情" : "预览"} ↗</span>`;
    row.onclick = () => preview(r);
    return row;
  }));
}

async function query(next) {
  const serial = ++request;
  const args = new URLSearchParams(params);
  if (kind) args.set("kind", kind);
  args.set("page", next);
  try {
    const data = await api("library?" + args);
    if (serial !== request) return;
    if (!data.available) {
      closeLibrary();
      return;
    }
    if (next > 1 && !data.items.length) return query(1);
    $("allMaterials").hidden = false;
    $("library").hidden = false;
    document.body.classList.add("libraryOpen");
    page = next;
    render(data);
  } catch (e) {
    if (serial === request) toast("读取资料失败：" + e.message);
  }
}

export function initLibrary(detail) {
  openReport = detail;
  const form = $("libFilters");
  form.elements["lib-category"].add(new Option("全部报送类别", ""));
  for (const title of Object.values(state.cfg.categories)) form.elements["lib-category"].add(new Option(title, title));
  function apply() {
    params = new URLSearchParams();
    for (const [key, value] of new FormData(form)) params.set(key.slice(4), value);
    query(1);
  }
  form.onsubmit = (e) => { e.preventDefault(); apply(); };
  form.onchange = (e) => { if (e.target.tagName === "SELECT" || e.target.type === "checkbox") apply(); };
  form.onreset = () => { kind = ""; queueMicrotask(apply); };
  $("libKinds").onclick = (e) => {
    const target = e.target.closest("button");
    if (!target) return;
    kind = target.dataset.type;
    apply();
  };
  $("libNext").onclick = () => { query(page + 1); window.scrollTo(0, 0); };
  $("libPrev").onclick = () => { query(page - 1); window.scrollTo(0, 0); };
  $("preview").onclose = clearPreview;
}

export function refreshLibrary() { return query(page); }
export function openLibrary() { return query(1); }
export function closeLibrary() {
  ++request;
  $("library").hidden = true;
  document.body.classList.remove("libraryOpen");
}
