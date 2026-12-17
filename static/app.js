"use strict";
const $ = (id) => document.getElementById(id);
const on = (id, fn) => ($(id).onclick = fn);
// 所有可能来自报送者的文本在拼入 HTML 前都要转义。
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (x) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[x],
  );
const opts = (obj, label = "") =>
  (label ? '<option value="">' + label + "</option>" : "") +
  Object.entries(obj)
    .map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`)
    .join("");
const path = {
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
};
const icon = (name, size = 18) =>
  `<svg width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="${path[name]}"/></svg>`;

Object.assign(path, {
  map: "M2 5l7-3 6 3 7-3v17l-7 3-6-3-7 3ZM9 2v17M15 5v17",
  wave: "M2 12h5l3-9 4 18 3-9h5",
  person: "M15 7a3 3 0 1 1-6 0 3 3 0 0 1 6 0ZM5 20a7 7 0 0 1 14 0M19 10h4m-2-2v4",
  house: "M2 11l10-9 10 9M5 10v11h14V10M10 21v-7h4v7",
  energy: "M14 2L4 14h7l-1 8 10-13h-7Z",
  mountain: "M2 20L9 6l4 8 4-12 6 18ZM6 13l3 2 3-3",
});
document
  .querySelectorAll("[data-icon]")
  .forEach((el) => el.insertAdjacentHTML("afterbegin", icon(el.dataset.icon)));
// 保留已成功加载的页码和条件，导出使用同一范围。
let cfg,
  page = 1,
  filter = "",
  timer,
  objectURL,
  serial = 0;
const form = $("filters"),
  field = (name) => form.elements.namedItem(name);
const colors = ["#0052d9", "#f58b39", "#29a5f5", "#07b592", "#8c65e9"];

// 弹窗位于浏览器顶层，提示条也要移入当前弹窗才能可见。
function toast(message) {
  const t = $("toast");
  ($("modal").open ? $("modal") : document.body).append(t);
  t.textContent = message;
  t.hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => (t.hidden = true), 4000);
}
// 预览结束后暂停音视频并释放对象地址，避免关闭弹窗后后台继续播放或占用内存。
function release() {
  $("content")
    .querySelectorAll("audio, video")
    .forEach((media) => {
      media.pause();
      media.removeAttribute("src");
      media.load();
    });
  if (objectURL) URL.revokeObjectURL(objectURL);
  objectURL = null;
}
function openBox(title, html) {
  release();
  $("title").textContent = title;
  $("content").innerHTML = html;
  $("toast").hidden = true;
  $("modal").showModal();
  $("content").scrollTop = 0;
}
function closeBox() {
  $("modal").close();
  release();
  $("content").replaceChildren();
}
on("close", closeBox);
$("modal").onclose = () => {
  release();
  $("content").replaceChildren();
};
let authBlocked = false;
// 统一携带本次会话的令牌。表单由浏览器设置边界，下载则保留二进制内容。
async function api(path, method = "GET", data, blob = false) {
  const headers = {},
    token = sessionStorage.getItem("token");
  if (token) headers.Authorization = "Bearer " + token;
  if (data && !(data instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    data = JSON.stringify(data);
  }
  const r = await fetch("/api/" + path, { method, headers, body: data });
  if (r.status === 401) {
    if (!authBlocked) {
      const key = prompt("请输入部署时设置的访问令牌");
      if (key) {
        sessionStorage.setItem("token", key);
        location.reload();
        return new Promise(() => {});
      }
      authBlocked = true;
    }
    throw Error("未提供有效访问令牌");
  }
  if (!r.ok) throw Error((await r.json().catch(() => ({}))).error || "请求失败 " + r.status);
  return blob ? r.blob() : r.json();
}
window.addEventListener("unhandledrejection", (e) => {
  const msg = e.reason?.message || (typeof e.reason === "string" ? e.reason : "请求失败");
  toast(msg);
  e.preventDefault();
});
// 防止用户双击触发并发重复提交。
function withLock(btn, fn) {
  return async (...args) => {
    if (!btn || btn.disabled) return;
    btn.disabled = true;
    try {
      return await fn(...args);
    } finally {
      if (btn.isConnected) btn.disabled = false;
    }
  };
}
function download(url, name) {
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
}
function plot() {
  const el = $("trend");
  if (!el || !el.clientWidth) return;
  const data = days(),
    w = el.clientWidth,
    h = el.clientHeight,
    baseline = h - 28;
  if (!data.length) {
    el.innerHTML = '<div class="pie muted">暂无记录</div>';
    return;
  }
  const step = Math.ceil(Math.max(...data.map((a) => a[1])) / 4);
  const X = (i) => (data.length === 1 ? w / 2 : 32 + ((w - 56) * i) / (data.length - 1)),
    Y = (n) => baseline - (n / (4 * step)) * (baseline - 15);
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
const cols = [
  "震情发生时间",
  "地理位置",
  "数据来源",
  "灾情类别",
  "子类 / 指标",
  "指标数据",
  "载体",
  "操作",
];
const widths = [107, 150, 158, 119, 117, 102, 77, 59];
const tags = ["#0052d9", "#b75309", "#096ec7", "#00816c", "#7241c9"];
const picture = ["file", "image", "audio", "video", "file"];
const catIcons = ["list", "wave", "person", "house", "energy", "mountain"];
let view = "home",
  last,
  size = 10,
  panelOpen = innerWidth >= 1200;
const hidden = new Set();
const small = () => innerWidth <= 960;
const days = () => last.days.map((d) => [d.label, d.n]);
const observer = new ResizeObserver(() => {
  if (last && view === "home") plot();
});
observer.observe($("trend"));
function categories() {
  $("categories").innerHTML = Object.entries({ 0: "全部灾情", ...cfg.categories })
    .map(
      ([k, v]) =>
        `<button data-cat="${k === "0" ? "" : k}" title="${v}">${icon(catIcons[k])}<span>${v}</span></button>`,
    )
    .join("");
  $("categories").onclick = (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    field("category").value = b.dataset.cat;
    dismiss();
    apply();
  };
}
function dismiss() {
  document.body.classList.remove("open");
  $("mask").hidden = true;
}
function changeView(next) {
  dismiss();
  view = next;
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
  $("side").hidden = next !== "data" || !panelOpen || innerWidth < 1200;
  document
    .querySelectorAll("button[data-view]")
    .forEach((b) => b.classList.toggle("active", b.dataset.view === next));
  if (last) render(last);
  window.scrollTo(0, 0);
}
function showPanel(filters) {
  $("side").hidden = filters ? false : !$("side").hidden;
  if (view === "data" && innerWidth >= 1200) panelOpen = !$("side").hidden;
  if (filters) {
    $("filterPane").open = true;
    $("infoPane").open = false;
    $("filterPane").scrollIntoView({ block: "nearest" });
  }
}
function chart(d) {
  const s = d.summary;
  const nums = [s.total, s.events, s.provinces, s.files];
  const labels = ["灾情记录", "地震事件", "涉及省级区域", "附件数量"];
  const values = d.days.map((a) => a.n);
  const x = values
    .map(
      (n, i) =>
        `${(i * 98) / Math.max(values.length - 1, 1) + 1},${40 - (34 * n) / Math.max(...values)}`,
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
  const counts = Object.values(cfg.categories).map(
    (name) => d.kinds.find((x) => x.label === name)?.n || 0,
  );
  let end = 0;
  const fill = counts
    .map((n, i) => {
      const start = end;
      end += (100 * n) / (s.total || 1);
      return n
        ? `${colors[i]} ${start}% ${Math.max(start, end - 0.35)}%,white ${Math.max(start, end - 0.35)}% ${end}%`
        : "";
    })
    .filter(Boolean)
    .join(",");
  $("distribution").innerHTML =
    `<div class="pie"><div class="ring" style="background:${fill ? "conic-gradient(" + fill + ")" : "#edf0f5"}"><div class="hole"><b>${s.total}</b><small>记录总数</small></div></div><div class="legend">${Object.entries(
      cfg.categories,
    )
      .map(
        ([k, name], i) =>
          `<button data-kind="${k}"><i style="background:${colors[i]}"></i>${name}<span class="space"></span><b>${counts[i]}</b><small>${+((counts[i] * 100) / (s.total || 1)).toFixed(1)}%</small></button>`,
      )
      .join("")}</div></div>`;
  if (view === "home") plot();
}
// 同一组筛选项贯穿三个视图。清除分类保留其余条件。
function chips() {
  const labels = { source: cfg.sources, carrier: cfg.carriers, category: cfg.categories };
  const values = [...new URLSearchParams(filter)];
  $("chips").innerHTML =
    values
      .map(
        ([k, v]) =>
          `<button data-remove="${k}">${esc(labels[k]?.[v] || ({ start: "自 ", end: "至 " }[k] || "") + v)}${icon("close", 13)}</button>`,
      )
      .join("") + (values.length ? '<button data-remove="all">重置筛选</button>' : "");
  const category = new URLSearchParams(filter).get("category") || "";
  document.querySelectorAll("[data-cat]").forEach((b) => {
    b.classList.toggle("active", category === b.dataset.cat);
    b.setAttribute("aria-pressed", String(category === b.dataset.cat));
  });
}
function table(d) {
  const show = (i) => view !== "data" || !hidden.has(i);
  const width = widths.reduce((s, x, i) => s + (show(i) ? x : 0), 0);
  const host = $("grid").querySelector("table");
  host.style.minWidth = width + "px";
  host.querySelector("colgroup").innerHTML = widths
    .map((x, i) => (show(i) ? `<col style="width:${(x * 100) / width}%">` : ""))
    .join("");
  host.querySelector("thead tr").innerHTML = cols
    .map((name, i) => (show(i) ? `<th>${name}</th>` : ""))
    .join("");
  $("list").innerHTML =
    d.items
      .map((r) => {
        const loc = r.location.split(" "),
          c = tags[+r.category - 1];
        const cells = [
          `${r.occurred.slice(0, 10)}<small>${r.occurred.slice(11)}</small>`,
          `<span title="${esc(r.location)}">${esc(loc[0] + " " + (loc[2] || ""))}</span><small title="${esc(r.location)}">${esc(loc.slice(3).join(" "))}</small>`,
          `<span title="${esc(r.origin)}">${esc(r.origin)}</span>`,
          `<span class="tag badge" style="background:${c}10;color:${c}">${r.kind}</span>`,
          `${r.subtype}<small>${r.metric}</small>`,
          esc(r.desc) || "—",
          `<span class="type">${icon(picture[r.carrier], 16)}${r.form}</span>`,
          `<button class="link" data-id="${r.id}">详情</button>`,
        ];
        return `<tr data-row="${r.id}">${cells.map((x, i) => (show(i) ? `<td${i === 5 ? ` title="${esc(r.desc)}"` : ""}>${x}</td>` : "")).join("")}</tr>`;
      })
      .join("") ||
    `<tr><td colspan="8" class="empty">${filter ? "没有匹配记录，请调整筛选条件" : "暂无报送，请接入数据" + (cfg.demo ? "" : "。查看模拟数据请用 demo.cmd 启动")}</td></tr>`;
  const total = Math.max(1, Math.ceil(d.summary.total / d.size));
  const pages = Array.from(
    { length: Math.min(small() ? 3 : 5, total) },
    (_, i) => Math.max(1, Math.min(page - (small() ? 1 : 2), total - (small() ? 2 : 4))) + i,
  );
  $("pager").innerHTML =
    `<small id="pageInfo">共 ${d.summary.total} 条　第 ${page} / ${total} 页</small><span class="space"></span><select aria-label="每页数量" id="size">${[10, 20, 50].map((n) => `<option ${n === size ? "selected" : ""} value="${n}">${n} 条/页</option>`).join("")}</select><button id="prev" aria-label="上一页" ${page <= 1 ? "disabled" : ""}>${icon("prev", 14)}</button>${pages.map((n) => `<button data-page="${n}" class="${page === n ? "on" : ""}">${n}</button>`).join("")}<button id="next" aria-label="下一页" ${page >= total ? "disabled" : ""}>${icon("next", 14)}</button>`;
  $("size").onchange = (e) => {
    size = Number(e.target.value);
    load(1);
  };
  on("prev", () => load(page - 1));
  on("next", () => load(page + 1));
}
function render(d) {
  last = d;
  $("count").textContent = d.summary.total + " 条";
  chart(d);
  chips();
  table(d);
  if (view === "map") atlas.show(d.points, filter);
}
function setup() {
  $("mode").textContent = cfg.demo ? "模拟数据" : "正式库";
  categories();
  document.querySelectorAll("nav button").forEach((b) => {
    b.title = b.textContent;
    b.addEventListener("click", dismiss);
    if (b.dataset.view) b.onclick = () => changeView(b.dataset.view);
  });
  $("columns").innerHTML = cols
    .slice(0, -1)
    .map((c, i) => `<label><input type="checkbox" checked value="${i}">${c}</label>`)
    .join("");
  $("columns").onchange = (e) => {
    const i = Number(e.target.value);
    if (e.target.checked) hidden.delete(i);
    else hidden.add(i);
    if (last) table(last);
  };
  on("panel", () => showPanel(false));
  on("hideSide", () => showPanel(false));
  on("toMap", () => changeView("map"));
  on("showFilters", () => showPanel(true));
  on("new", () => add());
  on("csv", () => $("export").click());
  on("mask", dismiss);
  on("fold", () => {
    if (small()) {
      $("side").hidden = true;
      $("mask").hidden = !document.body.classList.toggle("open");
    } else document.body.classList.toggle("fold");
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
  on("help", () =>
    openBox(
      "使用说明",
      `<p>左栏直接切换灾情类型。“全部灾情”保留其他条件，重置筛选可查看所有记录。</p><p>在灾情地图中点选位置，查看对应范围和最新报送。区县参考点只用于粗略定位。范围来自录入的半径，模拟数据仅供演示。</p><p>接入数据时可以上传表格和原件，也可在文字接入、详情中补录坐标。正式库与模拟库分开保存，空库可用 demo.cmd 另行启动演示。</p><p>每 30 秒刷新。按入库时间保留 ${cfg.days} 天。</p><a href="/static/map-sources.txt" target="_blank">底图来源与使用说明</a>`,
    ),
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
    if (r) detail(r.dataset.row);
  });
  on("pager", (e) => {
    if (e.target.dataset.page) load(Number(e.target.dataset.page));
  });
  changeView("home");
}
// 只在用户更改位置时写入 geo，保存纯文字更正不会覆盖原来的坐标来源。
function geoForm(geo) {
  return `<details id="geoEditor" ${geo ? "open" : ""}><summary>位置与范围${geo?.simulated ? " · 模拟数据" : ""}</summary><p>WGS84 坐标，可只填经纬度。多层半径从小到大填写，单位为千米。</p><div class="cols"><label>经度<input type="number" step="any" min="-180" max="180" id="lon" value="${geo?.lon ?? ""}"></label><label>纬度<input type="number" step="any" min="-85" max="85" id="lat" value="${geo?.lat ?? ""}"></label></div><label>范围半径（千米）<input id="radii" placeholder="如 10,25,50" value="${geo?.radii.join(", ") || ""}"></label></details>`;
}
function locationInput() {
  const fields = ["lon", "lat", "radii"].map($);
  if (fields.every((x) => x.value === x.defaultValue && !x.validity.badInput)) return {};
  if (fields.some((x) => !x.reportValidity())) throw Error("请检查坐标");
  const [x, y, r] = fields.map((i) => i.value.trim());
  if (!x && !y && !r) return { geo: null };
  if (!x || !y) throw Error("请同时填写经度和纬度");
  const radii = r
    ? r
        .split(/[,，]/)
        .map((s) => s.trim())
        .filter((s) => s !== "")
        .map((s) => {
          const n = Number(s);
          if (!Number.isFinite(n)) throw Error("半径须为有效数字");
          return n;
        })
    : [];
  return {
    geo: { lon: Number(x), lat: Number(y), radii },
  };
}
// 每次请求分配一个序号。只允许最后发起的请求更新当前页面。
async function load(next = page, params = filter) {
  const request = ++serial;
  try {
    const d = await api("reports?map=1&size=" + size + "&page=" + next + "&" + params);
    if (request !== serial) return;
    // 删掉最后一页的末条记录后，回到有数据的第一页。
    if (!d.items.length && next > 1) return load(1, params);
    page = next;
    filter = params;
    if (!params) {
      const select = field("province"),
        v = select.value;
      select.innerHTML = opts(
        Object.fromEntries(d.areas.map((a) => [a.label, a.label])),
        "全部地区",
      );
      select.value = v;
    }
    if (document.activeElement !== $("global"))
      $("global").value = new URLSearchParams(filter).get("q") || "";
    render(d);
    $("status").className = "";
    $("status").textContent = "服务在线";
    $("subtitle").textContent =
      (cfg.demo ? "模拟数据　·　" : "") +
      "更新于 " +
      new Date().toLocaleTimeString("zh-CN", { hour12: false }) +
      "　·　每 30 秒刷新";
  } catch (e) {
    if (request !== serial) return;
    $("status").className = "off";
    $("status").textContent = "刷新失败";
    throw e;
  }
}
// 移除空筛选项，筛选条件变化时从第一页重新查。
function apply() {
  return load(1, new URLSearchParams([...new FormData(form)].filter(([, v]) => v)).toString());
}
form.onsubmit = (e) => {
  e.preventDefault();
  apply().then(() => {
    if (view !== "data" || innerWidth < 1200) $("side").hidden = true;
  });
};
form.onchange = (e) => {
  if (e.target.tagName === "SELECT") apply();
};

function reset() {
  HTMLFormElement.prototype.reset.call(form);
  field("category").value = "";
  $("q").value = "";
  return load(1, "");
}

on("reset", reset);
on("refresh", () => load());
on("export", async () => {
  const url = URL.createObjectURL(await api("export?" + filter, "GET", null, true));
  download(url, "MSHD.csv");
  setTimeout(() => URL.revokeObjectURL(url), 5000);
});
function info(r) {
  return (
    "<dl>" +
    [
      ["一体化编码", "<code>" + r.id + "</code>"],
      ["地理位置", esc(r.location)],
      ["发生时间", r.occurred],
      ["报送来源", r.source_group + " · " + r.origin],
      ["载体形式", r.form],
      ["灾情类别", r.kind + " / " + r.subtype],
      ["指标名称", r.metric],
      ...(r.received ? [["入库时间", new Date(r.received * 1000).toLocaleString("zh-CN")]] : []),
    ]
      .map(([k, v]) => "<dt>" + k + "</dt><dd>" + v + "</dd>")
      .join("") +
    "</dl>"
  );
}
let detailSeq = 0;
// 先显示文字，再按需获取附件。等待期间用户可能关闭或切换详情。
async function detail(id) {
  const seq = ++detailSeq;
  const r = await api("reports/" + id);
  if (seq !== detailSeq) return;
  openBox(
    "灾情详情",
    info(r) +
      '<div id="preview"></div><label>指标数据<textarea maxlength="2000" id="desc">' +
      esc(r.desc) +
      "</textarea></label>" +
      geoForm(r.geo) +
      '<div class="row"><button id="save" class="primary">保存修改</button><button class="danger" id="del">删除记录</button></div>',
  );
  on(
    "save",
    withLock($("save"), async () => {
      await api("reports/" + id, "PATCH", { desc: $("desc").value, ...locationInput() });
      closeBox();
      await load();
      toast("已保存");
    }),
  );
  on(
    "del",
    withLock($("del"), async () => {
      if (confirm("确认永久删除该记录及附件？")) {
        await api("reports/" + id, "DELETE");
        closeBox();
        await load();
        toast("已删除");
      }
    }),
  );
  if (r.ext) {
    const preview = $("preview"),
      blob = await api("files/" + id, "GET", null, true);
    if (seq !== detailSeq || !preview.isConnected || !$("modal").open) return;
    objectURL = URL.createObjectURL(blob);
    const tag = ["", "img", "audio", "video"][r.carrier];
    if (tag) {
      const el = document.createElement(tag);
      el.controls = true;
      el.alt = "灾情附件";
      el.src = objectURL;
      preview.append(el);
    }
    preview.insertAdjacentHTML(
      "beforeend",
      '<button id="download" class="link">下载附件 · ' + esc(r.ext.toUpperCase()) + "</button>",
    );
    on("download", () => download(objectURL, id + "." + r.ext));
  }
}
const example = "632626200206202105220204001010302001";
function tabs(mode) {
  const names = { text: "文字", sheet: "导入表格", media: "上传附件" };
  return (
    '<div class="row">' +
    Object.keys(names)
      .map(
        (k) => `<button data-tab="${k}" class="${mode === k ? "tint" : ""}">${names[k]}</button>`,
      )
      .join("") +
    "</div>"
  );
}
// 文字提交 JSON。表格与媒体走同一上传接口，按模式区分解析方式。
function add(mode = "text", id = "") {
  const input =
    mode === "text"
      ? `<label>36 位一体化编码<input id="code" required maxlength="36" value="${id}" placeholder="输入载体码为 0 的编码"></label>
 <button type="button" id="check">预览解码</button> <button type="button" id="builder" class="link">按字段编码</button><div id="result"></div>`
      : `<label>选择文件<input required id="file" name="file" type="file" ${mode === "media" ? "multiple" : 'accept=".csv,.xls,.xlsx"'}></label>
 <p>${mode === "media" ? "文件名为 36 位编码加扩展名。支持 PNG、JPG、GIF、MP3、WAV、MP4、WebM、PDF 和 BIN。" : "支持 UTF-8/GB18030 CSV、XLS 和 XLSX。首表前两列为 id 和 desc（或 description），编码列设为文本，最多 1000 行。"} 单次最多 25 MiB，任一记录有误则整批取消。</p>`;
  openBox(
    "接入数据",
    tabs(mode) +
      '<form id="entry">' +
      input +
      (mode === "sheet"
        ? ""
        : '<label style="margin-top:14px">指标数据或说明<textarea name="desc" id="desc" maxlength="2000"></textarea></label>') +
      (mode === "text" ? geoForm() : "") +
      '<div class="row"><button class="primary">确认接入</button></div></form>',
  );
  document.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => add(b.dataset.tab)));
  if (mode === "text") {
    on("check", async () => {
      $("result").innerHTML = info(await api("codec", "POST", { id: $("code").value.trim() }));
    });
    $("code").oninput = () => $("result").replaceChildren();
    on("builder", () => translate(true));
  }
  const submitBtn = $("entry").querySelector("button.primary");
  $("entry").onsubmit = async (e) => {
    e.preventDefault();
    if (submitBtn.disabled) return;
    submitBtn.disabled = true;
    try {
      let response;
      if (mode === "text")
        response = await api("reports", "POST", {
          id: $("code").value.trim(),
          desc: $("desc").value,
          ...locationInput(),
        });
      else {
        const data = new FormData(e.target);
        data.set("mode", mode);
        response = await api("import", "POST", data);
      }
      closeBox();
      await reset();
      toast("已接入 " + response.inserted + " 条记录");
    } finally {
      if (submitBtn.isConnected) submitBtn.disabled = false;
    }
  };
}
on("add", () => add());
// 组码时子类和指标随大类重建，选项值按编码宽度补零。
function translate(build = false) {
  const input = build
    ? `<label>查找区划（地名或数字前缀）<input id="term" placeholder="例如果洛新村"></label>
 <button type="button" id="lookup">查找区划</button><select style="margin:8px 0" id="locationsList" aria-label="匹配区划"></select>
 <div class="cols"><label>地理码<input name="region" required maxlength="12" value="${example.slice(0, 12)}"></label>
 <label>时间码（年月日时分秒）<input name="time" required maxlength="14" value="${example.slice(12, 26)}"></label>
 <label>来源<select name="source">${opts(cfg.sources)}</select></label><label>载体<select name="carrier">${opts(cfg.carriers)}</select></label>
 <fieldset id="cat"><legend>灾情大类</legend>${Object.entries(cfg.categories)
   .map(
     ([key, name]) =>
       `<label><input type="radio" name="category" value="${key}" ${key === "1" ? "checked" : ""}>${name}</label>`,
   )
   .join("")}</fieldset>
 <label>子类<select name="subtype" id="sub"></select></label></div><label>指标<select name="metric" id="metric"></select></label>`
    : `<label>36 位一体化编码<input name="id" id="code" maxlength="36" required value="${example}"></label>`;
  openBox(
    "编码工具",
    '<div class="row"><button id="decode" class="' +
      (!build ? "tint" : "") +
      '">解析编码</button><button id="build" class="' +
      (build ? "tint" : "") +
      '">生成编码</button></div><form id="codec">' +
      input +
      '<button class="primary">' +
      (build ? "生成并核验" : "解析") +
      '</button></form><div id="result"></div>',
  );
  on("decode", () => translate());
  on("build", () => translate(true));
  if (build) {
    const numbered = (arr, n) =>
      opts(Object.fromEntries(arr.map((s, i) => [String(i + 1).padStart(n, "0"), s])));
    $("cat").onchange = () => {
      $("sub").innerHTML = numbered(cfg.types[$("codec").elements.category.value], 2);
      $("metric").innerHTML = numbered(cfg.metrics[$("codec").elements.category.value], 3);
    };
    $("cat").onchange();
    $("locationsList").onchange = () => {
      $("codec").elements.region.value = $("locationsList").value;
      $("result").replaceChildren();
    };
    on(
      "lookup",
      withLock($("lookup"), async () => {
        const results = await api("regions?q=" + encodeURIComponent($("term").value));
        $("locationsList").innerHTML = opts(
          Object.fromEntries(results.map((r) => [r.code, r.location])),
        );
        if (results.length) $("locationsList").onchange();
        else toast("未找到区划");
      }),
    );
  }
  $("codec").oninput = () => $("result").replaceChildren();
  $("codec").onsubmit = async (e) => {
    e.preventDefault();
    const r = await api("codec", "POST", Object.fromEntries(new FormData(e.target)));
    $("result").innerHTML =
      info(r) +
      (r.carrier === "0"
        ? '<button id="use">用此编码接入文字</button>'
        : "<p>请将附件命名为以上编码加扩展名后上传。</p>");
    if ($("use")) on("use", () => add("text", r.id));
  };
}
on("translate", () => translate());
on("audit", async () => {
  const rows = await api("audit"),
    labels = { insert: "接入", patch: "修改", delete: "删除", expire: "过期清理" };
  openBox(
    "管理日志",
    `<p>按入库时间保留 ${cfg.days} 天。启动时和每 10 分钟清理一次，以下为最近 100 次变动。</p><div class="row"><button id="expire">清理到期数据</button></div>` +
      rows
        .map(
          (r) =>
            `<p>${new Date(r.stamp * 1000).toLocaleString("zh-CN")}　${labels[r.action]} · ${r.amount} 条</p><code>${esc(r.target) || "批量操作"}</code>`,
        )
        .join(""),
  );
  on(
    "expire",
    withLock($("expire"), async () => {
      if (confirm("确认清理到期记录及附件？")) {
        const r = await api("expire", "POST", { confirm: true });
        closeBox();
        await load();
        toast("已清理 " + r.expired + " 条记录");
      }
    }),
  );
});
// 先取字典再绑定筛选项。用户查看弹窗或未授权时暂停定时刷新。
async function init() {
  try {
    cfg = await api("config");
  } catch (e) {
    $("status").textContent = "连接失败";
    $("status").classList.add("off");
    toast(e?.message || "无法连接服务");
    return;
  }
  setup();
  field("carrier").innerHTML = opts(cfg.carriers, "全部载体");
  field("source").innerHTML = opts(cfg.sources, "全部来源");
  $("retention").textContent = "数据保留 " + cfg.days + " 天";
  await reset();
  setInterval(() => {
    if (!document.hidden && !$("modal").open && !authBlocked) load();
  }, 30000);
}
init();
