import { api } from "./api.js";

const $ = (id) => document.getElementById(id);
const filters = $("filters");
const datasets = [...document.querySelectorAll("[data-dataset]")];
const labels = { wenchuan: "汶川 2008", maduo: "玛多 2021" };
const titles = { catalog: "USGS 地震目录", loss: "待映射灾损" };
const columns = {
  catalog: ["资料范围", "USGS 事件 ID", "震发时间（UTC）", "震级", "深度（km）", "USGS 地点", "出处"],
  loss: ["资料范围", "统计地区", "灾损指标", "原始值与单位", "统计截至", "出处"],
};
let dataset = "catalog";
let page = 1;
let requestId = 0;

function element(tag, value) {
  const node = document.createElement(tag);
  node.textContent = value == null || value === "" ? "—" : value;
  return node;
}

function cutoff(row) {
  return row.as_of_local || (row.relative_cutoff ? "原文为相对时间" : "原文未标明");
}

function renderFields(container, fields) {
  container.replaceChildren(...fields.flatMap(([key, value]) => [
    element("dt", key), element("dd", value),
  ]));
}

function showDetails(row, type) {
  const source = $("source");
  const address = new URL(row.source_url);
  source.hidden = address.protocol !== "https:";
  if (!source.hidden) source.href = address.href;
  const group = labels[row.collection];
  $("detail-title").textContent = type === "catalog" ? row.id : row.metric;
  const fields = type === "catalog"
    ? [
        ["资料范围", group], ["USGS 事件 ID", row.id], ["震发时间（UTC）", row.time],
        ["原始地点", row.place], ["经度 / 纬度", [row.longitude, row.latitude].join(" / ")],
        ["震级 / 类型", [row.mag, row.magType].filter(Boolean).join(" / ")],
        ["震源深度（km）", row.depth], ["目录更新（UTC）", row.updated],
        ["发布目录 / 网络", ["USGS ComCat", row.net].join(" / ")],
        ["位置来源", row.locationSource], ["震级来源", row.magSource],
      ]
    : [
        ["资料范围", group], ["核对编号", row.observation_id], ["统计地区", row.area_as_reported],
        ["指标", row.metric], ["原始值 / 单位", row.value_as_reported + " / " + row.unit_as_reported],
        ["统计截至", row.as_of_local || row.relative_cutoff || "原文未标明"],
        ["时间精度", { hour: "小时", day: "日期", relative: "相对时间", unknown: "未标明" }[row.as_of_precision]],
        ["网页发布时间", row.publication_time_as_reported || row.publication_date || "未标明"],
        ["作报告日期", row.report_date || "未标明"], ["发布机构或报道来源", row.attribution],
        ["待映射原因", row.reason],
      ];
  fields.push(["原始文件", row.source_file], ["原始文件 SHA-256", row.source_sha256]);
  renderFields($("fields"), fields);
  $("catalog-quality").hidden = type !== "catalog";
  $("catalog-quality").open = false;
  if (type === "catalog") {
    renderFields($("quality-fields"), [
      ["事件类型", row.type], ["目录审查状态", row.status],
      ["台站数 nst", row.nst], ["方位角缺口 gap", row.gap], ["最近台站距 dmin", row.dmin],
      ["残差 rms", row.rms], ["水平误差", row.horizontalError], ["深度误差", row.depthError],
      ["震级误差", row.magError], ["震级台站数 magNst", row.magNst],
    ]);
  }
  $("details").showModal();
}

function renderRows(rows, type) {
  $("columns").replaceChildren(...columns[type].map((label) => {
    const cell = element("th", label);
    cell.scope = "col";
    return cell;
  }));
  if (!rows.length) {
    const row = document.createElement("tr");
    const cell = element("td", "当前筛选条件下没有资料");
    cell.colSpan = columns[type].length;
    row.append(cell);
    $("results").replaceChildren(row);
    return;
  }
  $("results").replaceChildren(...rows.map((record) => {
    const row = document.createElement("tr");
    const group = labels[record.collection];
    const values = type === "catalog"
      ? [group, record.id, record.time, [record.mag, record.magType].filter(Boolean).join(" "), record.depth, record.place]
      : [group, record.area_as_reported, record.metric, record.value_as_reported + " " + record.unit_as_reported, cutoff(record)];
    row.append(...values.map((value) => element("td", value)));
    const cell = document.createElement("td");
    const details = element("button", "查看来源");
    details.type = "button";
    details.addEventListener("click", () => showDetails(record, type));
    cell.append(details);
    row.append(cell);
    return row;
  }));
}

async function load(nextPage = 1) {
  const type = dataset;
  const serial = ++requestId;
  const params = new URLSearchParams([...new FormData(filters)].filter(([, value]) => value !== ""));
  params.set("dataset", type);
  params.set("page", nextPage);
  $("total").textContent = "正在读取资料";
  $("page").textContent = "";
  $("error").hidden = true;
  $("previous").disabled = $("next").disabled = true;
  $("results").replaceChildren();
  try {
    const result = await api("reference?" + params);
    if (serial !== requestId) return;
    page = result.page;
    $("catalog-count").textContent = result.totals.catalog;
    $("loss-count").textContent = result.totals.loss;
    $("total").textContent = result.total + " 条";
    const pages = Math.ceil(result.total / result.size);
    $("page").textContent = pages ? page + " / " + pages + " 页" : "";
    $("previous").disabled = page <= 1;
    $("next").disabled = page >= pages;
    renderRows(result.items, type);
  } catch (error) {
    if (serial !== requestId) return;
    $("total").textContent = "读取失败";
    $("error").textContent = error.message;
    $("error").hidden = false;
  }
}

function selectDataset(type) {
  if (type === dataset) return;
  dataset = type;
  for (const button of datasets) button.setAttribute("aria-pressed", button.dataset.dataset === type);
  $("results-title").textContent = titles[type];
  $("notice").textContent = type === "catalog"
    ? "事件名称表示资料收集范围。目录条目保留各自的 USGS 事件 ID。"
    : "日期按原文已明确的统计截至筛选。发布时间、原始单位和待映射原因可在来源详情中查看。";
  for (const id of ["start-label", "end-label"]) {
    const prefix = id === "start-label" ? "开始" : "结束";
    $(id).firstChild.textContent = prefix + (type === "catalog" ? "日期（UTC）" : "统计日期");
  }
  filters.reset();
  filters.elements.q.placeholder = type === "catalog" ? "原始 ID、地点或震级类型" : "地区、指标、原始单位或发布机构";
  filters.elements.min_mag.disabled = type !== "catalog";
  $("magnitude").hidden = type !== "catalog";
  $("columns").replaceChildren();
}

for (const button of datasets) button.addEventListener("click", () => selectDataset(button.dataset.dataset));
filters.addEventListener("submit", (event) => { event.preventDefault(); load(); });
$("previous").addEventListener("click", () => load(page - 1));
$("next").addEventListener("click", () => load(page + 1));
filters.addEventListener("reset", () => queueMicrotask(() => load()));
if (location.hash === "#loss") selectDataset("loss");
else load();
