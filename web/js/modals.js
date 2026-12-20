/**
 * 弹窗抽屉管理：灾情详情、数据接入、一体化编解码工具、管理日志与使用说明。
 */

import { api, download, toast, withLock } from "./api.js";
import { $, EXAMPLE_CODE, esc, on, opts, state } from "./state.js";

let objectURL = null;
let detailSeq = 0;

/** 预览结束后暂停音视频并释放对象地址，避免关闭弹窗后后台继续播放。 */
export function release() {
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

export function openBox(title, html) {
  release();
  $("title").textContent = title;
  $("content").innerHTML = html;
  $("toast").hidden = true;
  $("modal").showModal();
  $("content").scrollTop = 0;
}

export function closeBox() {
  $("modal").close();
  release();
  $("content").replaceChildren();
}

export function bindModalClose() {
  on("close", closeBox);
  $("modal").onclose = () => {
    release();
    $("content").replaceChildren();
  };
}

function info(r) {
  return (
    "<dl>" +
    [
      ["一体化编码", `<code>${esc(r.id)}</code>`],
      ["地理位置", esc(r.location)],
      ["发生时间", esc(r.occurred)],
      ["报送来源", `${esc(r.source_group)} · ${esc(r.origin)}`],
      ["载体形式", esc(r.form)],
      ["灾情类别", `${esc(r.kind)} / ${esc(r.subtype)}`],
      ["指标名称", esc(r.metric)],
      ...(r.received ? [["入库时间", new Date(r.received * 1000).toLocaleString("zh-CN")]] : []),
    ]
      .map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`)
      .join("") +
    "</dl>"
  );
}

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
  return { geo: { lon: Number(x), lat: Number(y), radii } };
}

export async function openDetail(id, { onReload }) {
  const seq = ++detailSeq;
  const path = "reports/" + id;
  const status = new URLSearchParams(state.filter).get("status") || "active";
  const suffix = "?status=" + status;
  const r = await api(path + suffix);
  if (seq !== detailSeq) return;
  const labels = { active: "有效", expired: "失效", archived: "归档" };
  const canManage = state.cfg.role !== "viewer";
  const editor = r.status === "active" && canManage ?
    '<label>指标数据<textarea maxlength="2000" id="desc">' +
    esc(r.desc) + "</textarea></label>" + geoForm(r.geo) :
    '<p>指标数据：' + esc(r.desc) + "</p>";
  openBox(
    "灾情详情",
    info(r) +
      '<p>状态：' + labels[r.status] + '</p><div id="preview"></div>' + editor +
      '<div class="row"><button id="versions">历史版本</button>' +
      (r.status === "active" && canManage ? '<button id="save" class="primary">保存修改</button>' : "") +
      (r.status !== "archived" && canManage ? '<button class="danger" id="del">归档记录</button>' : "") +
      '</div><div id="versionList"></div>',
  );
  on("versions", withLock($("versions"), async () => {
    const result = await api(path + "/history");
    if (seq !== detailSeq || !$("versionList")) return;
    $("versionList").innerHTML = `<p>当前版本 v${result.version}</p>` +
      result.history.map((v) =>
        `<p>v${v.version} · ${labels[v.record.status]} · ${new Date(v.changed_at * 1000).toLocaleString("zh-CN")}</p><p>${esc(v.record.desc)}</p>`
      ).join("");
  }));
  if ($("save")) on(
    "save",
    withLock($("save"), async () => {
      await api("reports/" + id, "PATCH", { desc: $("desc").value, ...locationInput() });
      closeBox();
      await onReload();
      toast("已保存");
    }),
  );
  if ($("del")) on(
    "del",
    withLock($("del"), async () => {
      if (confirm("确认归档该记录？归档后仍可通过状态筛选查看。")) {
        await api("reports/" + id, "DELETE");
        closeBox();
        await onReload();
        toast("已归档");
      }
    }),
  );
  if (r.ext) {
    const preview = $("preview");
    const blob = await api("files/" + id + suffix, "GET", null, true);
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
      `<button id="download" class="link">下载附件 · ${esc(r.ext.toUpperCase())}</button>`,
    );
    on("download", () => download(objectURL, id + "." + r.ext));
  }
}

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

export function openAdd(mode = "text", id = "", callbacks = {}) {
  const { onReset } = callbacks;
  const input =
    mode === "text"
      ? `<label>36 位一体化编码<input id="code" required maxlength="36" value="${esc(id)}" placeholder="输入载体码为 0 的编码"></label>
 <button type="button" id="check">预览解码</button> <button type="button" id="builder" class="link">按字段编码</button><div id="result"></div>`
      : `<label>选择文件<input required id="file" name="file" type="file" ${mode === "media" ? "multiple" : 'accept=".csv,.xls,.xlsx"'}></label>
 <p>${mode === "media" ? "文件名为 36 位编码加扩展名。支持 PNG、JPG、GIF、MP3、WAV、MP4、WebM、PDF 和 BIN。" : "支持 UTF-8/GB18030 CSV、XLS 和 XLSX。首表前两列为 id 和 desc（或 description），编码列设为文本，最多 1000 行。"} 单次最多 25 MiB，选择“遇错继续”时合法记录照常入库并生成错误报告；否则任一行有误整批回滚。</p>
 <label style="margin-top:10px"><input type="checkbox" name="on_error" value="continue" style="width:auto;min-height:0" checked> 遇错继续（隔离错误行并下载错误报告）</label>`;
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
  document
    .querySelectorAll("[data-tab]")
    .forEach((b) => (b.onclick = () => openAdd(b.dataset.tab, "", callbacks)));
  if (mode === "text") {
    on("check", async () => {
      $("result").innerHTML = info(await api("codec", "POST", { id: $("code").value.trim() }));
    });
    $("code").oninput = () => $("result").replaceChildren();
    on("builder", () => openCodecTool(true, callbacks));
  }
  const submitBtn = $("entry").querySelector("button.primary");
  $("entry").onsubmit = async (e) => {
    e.preventDefault();
    if (submitBtn.disabled) return;
    submitBtn.disabled = true;
    try {
      let response;
      if (mode === "text") {
        response = await api("reports", "POST", {
          id: $("code").value.trim(),
          desc: $("desc").value,
          ...locationInput(),
        });
      } else {
        const data = new FormData(e.target);
        data.set("mode", mode);
        response = await api("import", "POST", data);
      }
      closeBox();
      await onReset();
      if (response.failed) {
        const url = URL.createObjectURL(
          await api(
            "import/batches/" + response.batch_id + "/report?format=csv",
            "GET",
            null,
            true,
          ),
        );
        download(url, "MSHD-import-errors-" + response.batch_id + ".csv");
        setTimeout(() => URL.revokeObjectURL(url), 5000);
        toast(`已接入 ${response.inserted} 条，${response.failed} 条失败，已下载错误报告`);
      } else {
        toast("已接入 " + response.inserted + " 条记录");
      }
    } finally {
      if (submitBtn.isConnected) submitBtn.disabled = false;
    }
  };
}

export function openCodecTool(build = false, callbacks = {}) {
  const input = build
    ? `<label>查找区划（地名或数字前缀）<input id="term" placeholder="例如果洛新村"></label>
 <button type="button" id="lookup">查找区划</button><select style="margin:8px 0" id="locationsList" aria-label="匹配区划"></select>
 <div class="cols"><label>地理码<input name="region" required maxlength="12" value="${EXAMPLE_CODE.slice(0, 12)}"></label>
 <label>时间码（年月日时分秒）<input name="time" required maxlength="14" value="${EXAMPLE_CODE.slice(12, 26)}"></label>
 <label>来源<select name="source">${opts(state.cfg.sources)}</select></label><label>载体<select name="carrier">${opts(state.cfg.carriers)}</select></label>
 <fieldset id="cat"><legend>灾情大类</legend>${Object.entries(state.cfg.categories)
   .map(
     ([key, name]) =>
       `<label><input type="radio" name="category" value="${key}" ${key === "1" ? "checked" : ""}>${esc(name)}</label>`,
   )
   .join("")}</fieldset>
 <label>子类<select name="subtype" id="sub"></select></label></div><label>指标<select name="metric" id="metric"></select></label>`
    : `<label>36 位一体化编码<input name="id" id="code" maxlength="36" required value="${EXAMPLE_CODE}"></label>`;
  openBox(
    "编码工具",
    `<div class="row"><button id="decode" class="${!build ? "tint" : ""}">解析编码</button><button id="build" class="${build ? "tint" : ""}">生成编码</button></div><form id="codec">${input}<button class="primary">${build ? "生成并核验" : "解析"}</button></form><div id="result"></div>`,
  );
  on("decode", () => openCodecTool(false, callbacks));
  on("build", () => openCodecTool(true, callbacks));
  if (build) {
    const numbered = (arr, n) =>
      opts(Object.fromEntries(arr.map((s, i) => [String(i + 1).padStart(n, "0"), s])));
    $("cat").onchange = () => {
      $("sub").innerHTML = numbered(state.cfg.types[$("codec").elements.category.value], 2);
      $("metric").innerHTML = numbered(state.cfg.metrics[$("codec").elements.category.value], 3);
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
    if ($("use")) on("use", () => openAdd("text", r.id, callbacks));
  };
}

export async function openAudit({ onReload }) {
  const rows = await api("audit");
  const labels = { insert: "接入", patch: "修改", archive: "归档", delete: "删除", expire: "旧版清理", mark_expired: "到期失效" };
  openBox(
    "管理日志",
    `<p>有效期为入库后 ${state.cfg.days} 天。正式库在启动时及每 10 分钟检查到期记录。以下为最近 100 次变动。</p><div class="row"><button id="expire">标记到期失效</button></div>` +
      rows
        .map(
          (r) =>
            `<p>${new Date(r.stamp * 1000).toLocaleString("zh-CN")}　${labels[r.action] || esc(r.action)} · ${r.amount} 条</p><code>${esc(r.target) || "批量操作"}</code>`,
        )
        .join(""),
  );
  on(
    "expire",
    withLock($("expire"), async () => {
      if (confirm("确认将到期记录标记为失效？")) {
        const r = await api("expire", "POST", { confirm: true });
        closeBox();
        await onReload();
        toast("已标记 " + r.expired + " 条失效记录");
      }
    }),
  );
}

export function openHelp() {
  openBox(
    "使用说明",
    `<p>左栏切换灾情类型。默认查看有效记录，使用状态筛选可查失效及归档记录。</p><p>在灾情地图中点选位置，查看对应范围和最新报送。区县参考点只用于粗略定位。范围来自录入的半径，模拟数据仅供演示。</p><p>接入数据时可以上传表格和原件，也可在文字接入、详情中补录坐标。正式库与演示库分开保存，演练可使用 <code>python -m mshd --demo</code> 启动。</p><p>每 30 秒刷新。记录有效期为入库后 ${state.cfg.days} 天。</p><a href="/static/map-sources.txt" target="_blank">底图来源与使用说明</a>`,
  );
}
