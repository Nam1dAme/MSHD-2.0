/**
 * 弹窗抽屉管理：灾情详情、数据接入、一体化编解码工具、管理日志与使用说明。
 */

import { api, download, toast, withLock } from "./api.js";
import { $, EXAMPLE_CODE, esc, icon, on, opts, state } from "./state.js";
import { codePanel, releaseMedia, renderRecord } from "./dossier.js";

let closing;

export function openBox(title, html, kind = "") {
  const dialog = $("modal");
  closing?.cancel();
  closing = null;
  releaseMedia();
  dialog.dataset.kind = kind;
  $("recordMode").hidden = kind !== "record" || !state.cfg.demo;
  $("title").textContent = title;
  $("content").innerHTML = html;
  $("toast").hidden = true;
  if (!dialog.open) dialog.showModal();
  $("content").scrollTop = 0;
}

export async function closeBox() {
  const dialog = $("modal");
  if (!dialog.open || closing) return;
  if (dialog.animate && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const exit = dialog.animate([{ transform: "translateX(24px)", opacity: 0 }], {
      duration: 135,
      easing: "ease-in",
      fill: "forwards",
    });
    closing = exit;
    try {
      await exit.finished;
    } catch {
      // 等待期间切到了另一个抽屉，旧动画不能关闭新内容。
      return;
    } finally {
      if (closing === exit) closing = null;
      exit.cancel();
    }
  }
  dialog.close();
  releaseMedia();
  $("content").replaceChildren();
}

export function bindModalClose() {
  on("close", closeBox);
  $("modal").oncancel = (e) => {
    e.preventDefault();
    closeBox();
  };
  $("content").addEventListener("click", async (event) => {
    const copy = event.target.closest("[data-copy-code]");
    if (!copy) return;
    const code = copy.closest(".codePanel").querySelector("code");
    try {
      await navigator.clipboard.writeText(code.textContent);
      copy.innerHTML = icon("check", 15) + "已复制";
      setTimeout(() => {
        copy.innerHTML = icon("copy", 15) + "复制";
      }, 1800);
    } catch {
      // 未启用 HTTPS 的局域网浏览器可能不提供 clipboard。
      const selection = window.getSelection();
      selection.selectAllChildren(code);
      toast("已选中 36 位编码，请手动复制");
    }
  });
  $("modal").onclose = () => {
    if ($("modal").open) return;
    releaseMedia();
    $("content").replaceChildren();
  };
}

function info(r) {
  return (
    codePanel(r) +
    "<dl>" +
    [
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

export async function openDetail(id, { onReload, status: selectedStatus }) {
  openBox("报送档案", '<div class="recordLoading" role="status">正在读取资料…</div>', "record");
  const marker = $("content").firstElementChild;
  try {
    const status = selectedStatus ?? new URLSearchParams(state.filter).get("status");
    const suffix = status ? "?status=" + encodeURIComponent(status) : "";
    const r = await api("reports/" + id + suffix);
    if (!marker.isConnected || closing) return;
    renderRecord($("content"), r, {
      geoForm, locationInput, closeBox, onReload, toast, canManage: state.cfg.role !== "viewer",
    });
  } catch (error) {
    if (!marker.isConnected || closing) return;
    marker.innerHTML = `<p>${esc(error.message)}</p><button class="btn">重新读取</button>`;
    marker.querySelector("button").onclick = () => openDetail(id, { onReload });
  }
}

const batchLabels = { success: "已完成", partial: "部分成功", failed: "未导入" };

function reportTools() {
  return `<div class="batch-tools">
    <button data-format="csv">${icon("export", 15)} CSV</button>
    <button data-format="xlsx">${icon("export", 15)} Excel</button>
    <span role="status"></span>
  </div>`;
}

/** 下载永远走单独的 GET，下载失败不影响批次状态，也不重新提交文件。 */
function bindReports(root, id) {
  const note = root.querySelector(".batch-tools [role=status]");
  const buttons = root.querySelectorAll("[data-format]");
  for (const button of buttons) {
    button.onclick = async () => {
      const format = button.dataset.format;
      const label = format === "csv" ? "CSV" : "Excel";
      buttons.forEach((b) => (b.disabled = true));
      note.textContent = "正在获取报告…";
      try {
        const path = "import/batches/" + encodeURIComponent(id) + "/report?format=" + format;
        const url = URL.createObjectURL(await api(path, "GET", null, true));
        download(url, "MSHD-import-errors-" + id + "." + format);
        setTimeout(() => URL.revokeObjectURL(url), 5000);
        button.innerHTML = icon("export", 15) + label;
        note.textContent = label + " 已请求下载";
      } catch (err) {
        note.textContent = err.message;
        button.textContent = "重试 " + label;
      } finally {
        buttons.forEach((b) => (b.disabled = false));
      }
    };
  }
}

function showReceipt(result) {
  $("importReceipt")?.remove();
  const box = document.createElement("section");
  box.id = "importReceipt";
  box.setAttribute("aria-label", "导入结果");
  const message = result.error
    ? "整批未写入"
    : `已导入 ${result.inserted} 条${result.failed ? "，失败 " + result.failed + " 条" : ""}`;
  box.innerHTML = `<button class="receipt-close" aria-label="关闭导入结果">${icon("close")}</button>
    <div role="status">
      <strong>${esc(message)}</strong>
      <div class="batch-id">${esc(result.batch_id)}</div>
      ${
        result.error
          ? `<p>${esc(result.error)} · ${esc(result.error_code)}</p>
        <small>${esc(result.suggestion)}</small>`
          : ""
      }
    </div>
    <div class="receipt-actions"><button class="receipt-more">查看批次 ${icon("right", 14)}</button>
      ${result.failed || result.error ? reportTools() : ""}
    </div>`;
  box.querySelector(".receipt-close").onclick = () => box.remove();
  box.querySelector(".receipt-more").onclick = () => openBatch(result.batch_id);
  document.body.append(box);
  if (result.failed || result.error) {
    bindReports(box, result.batch_id);
    // 保留遇错继续的自动下载。失败时结果和重试按钮留在页面上。
    if (result.failed) box.querySelector("[data-format=csv]").click();
  } else {
    setTimeout(() => box.remove(), 6500);
  }
}

function batchRow(batch) {
  const stamp = new Date(batch.created_at * 1000).toLocaleString("zh-CN", { hour12: false });
  const count =
    batch.status === "failed"
      ? "已写入 0 条"
      : `已写入 ${batch.succeeded} 条${batch.failed ? " · 失败 " + batch.failed + " 条" : ""}`;
  return `<button class="batch-row" data-batch="${esc(batch.batch_id)}">
    <span class="batch-title">${icon(batch.mode === "media" ? "image" : "file", 16)}
      <span>${esc(batch.filename || batch.batch_id)}</span>
    </span>
    <span class="batch-state ${esc(batch.status)}">${esc(batchLabels[batch.status])}</span>
    <small>${esc(stamp)}</small><small>${esc(count)}</small>
  </button>`;
}

async function batchPanel(path, render, retry) {
  $("importReceipt")?.remove();
  openBox("导入批次", '<section id="batchPanel"><p role="status">正在读取…</p></section>');
  const panel = $("batchPanel");
  try {
    const data = await api("import/batches" + path);
    if (panel.isConnected) render(panel, data);
  } catch (err) {
    if (!panel.isConnected) return;
    panel.innerHTML = `<p role="alert">${esc(err.message)}</p><button>重新读取</button>`;
    panel.querySelector("button").onclick = retry;
  }
}

export function openBatches() {
  return batchPanel(
    "?limit=50",
    (panel, rows) => {
      if (!rows.length) {
        panel.innerHTML = `<div class="batch-empty">${icon("file", 30)}<h3>暂无导入批次</h3>
        <p>导入表格或上传附件后，可在这里查看结果和下载错误报告。</p></div>`;
        return;
      }
      panel.innerHTML = `<div class="batch-heading">最近 ${rows.length} 次文件导入
        <button class="link" id="reloadBatches">${icon("refresh", 14)} 刷新</button>
      </div>${rows.map(batchRow).join("")}`;
      on("reloadBatches", openBatches);
      panel.querySelectorAll("[data-batch]").forEach((b) => {
        b.onclick = () => openBatch(b.dataset.batch);
      });
    },
    openBatches,
  );
}

function errorRow(error, mode) {
  const where = error.line ? `第 ${error.line} ${mode === "media" ? "个文件" : "行"}` : "文件";
  return `<li>
    <span class="batch-code">${esc(where)} · ${esc(error.error_code)} · ${esc(error.field)}</span>
    <strong>${esc(error.message)}</strong>
    ${error.target ? `<code>${esc(error.target)}</code>` : ""}
    <small>${esc(error.suggestion)}</small>
  </li>`;
}

function openBatch(id) {
  return batchPanel(
    "/" + encodeURIComponent(id),
    (panel, batch) => {
      const strict = batch.strategy === "abort";
      const rolledBack = strict && batch.status === "failed";
      panel.innerHTML = `<div class="batch-heading">
        <button class="link" id="backBatches">${icon("prev", 14)} 批次列表</button>
        <span class="batch-state ${esc(batch.status)}">${esc(batchLabels[batch.status])}</span>
      </div>
      <h3>${esc(batch.filename || "文件导入")}</h3>
      <div class="batch-id">${esc(id)}</div>
      <p>${new Date(batch.created_at * 1000).toLocaleString("zh-CN", { hour12: false })}
        · ${strict ? "有错整批回滚" : "遇错继续"}</p>
      <strong>${
        rolledBack
          ? "整批未写入，仅报告首个错误"
          : `已导入 ${batch.succeeded} 条，失败 ${batch.failed} 条`
      }</strong>
      ${
        batch.errors.length
          ? `${reportTools()}<ol id="batchErrors"></ol>
        <button class="link" id="moreErrors">显示更多错误</button>`
          : ""
      }`;
      on("backBatches", openBatches);
      if (!batch.errors.length) return;
      bindReports(panel, id);
      let offset = 0;
      function more() {
        const rows = batch.errors.slice(offset, offset + 20);
        $("batchErrors").insertAdjacentHTML(
          "beforeend",
          rows.map((r) => errorRow(r, batch.mode)).join(""),
        );
        offset += rows.length;
        $("moreErrors").hidden = offset >= batch.errors.length;
      }
      on("moreErrors", more);
      more();
    },
    () => openBatch(id),
  );
}

function tabs(mode) {
  const names = { text: "文字", sheet: "导入表格", media: "上传附件" };
  return (
    '<div class="import-tabs" role="group" aria-label="接入方式">' +
    Object.entries(names)
      .map(
        ([key, label]) =>
          `<button data-tab="${key}" aria-pressed="${mode === key}">${label}</button>`,
      )
      .join("") +
    "</div>"
  );
}

function fileInput(mode) {
  const media = mode === "media";
  return `<label class="import-file">
      ${icon("upload", 22)}
      <strong id="selectedFile">${media ? "选择或拖入附件" : "选择或拖入表格"}</strong>
      <small>${media ? "支持多选" : "CSV、XLS、XLSX"} · 单次最多 25 MiB</small>
      <input required id="file" name="file" type="file" ${media ? "multiple" : 'accept=".csv,.xls,.xlsx"'}>
    </label>
    <p class="import-hint">${
      media
        ? "文件名为 36 位编码加扩展名。支持 PNG、JPG、GIF、MP3、WAV、MP4、WebM、PDF 和 BIN。"
        : "首表前两列为 id 和 desc（或 description），编码列须设为文本。最多 1000 行，CSV 支持 UTF-8 和 GB18030。"
    }</p>
    <label class="import-policy">
      <input type="checkbox" name="on_error" value="continue" checked>
      遇错继续
      <small>保留合法记录并自动下载错误报告。取消勾选后，任一条出错将整批回滚。</small>
    </label>`;
}

export function openAdd(mode = "text", id = "", callbacks = {}) {
  $("importReceipt")?.remove();
  const { onReset } = callbacks;
  const input =
    mode === "text"
      ? `<label>36 位一体化编码<input id="code" required maxlength="36" value="${esc(id)}" placeholder="输入载体码为 0 的编码"></label>
 <button type="button" id="check">预览解码</button> <button type="button" id="builder" class="link">按字段编码</button><div id="result"></div>`
      : fileInput(mode);
  openBox(
    "接入数据",
    tabs(mode) +
      '<form id="entry">' +
      input +
      (mode === "sheet"
        ? ""
        : '<label style="margin-top:14px">指标数据或说明<textarea name="desc" id="desc" maxlength="2000"></textarea></label>') +
      (mode === "text" ? geoForm() : "") +
      '<div class="row import-actions"><button type="button" id="batchLink" class="link">导入批次</button><button class="primary">确认接入</button></div></form>',
  );
  on("batchLink", openBatches);
  if (mode !== "text") {
    const picker = $("file");
    const label = $("selectedFile");
    const placeholder = label.textContent;
    picker.onchange = () => {
      const files = picker.files;
      label.textContent =
        files.length > 1 ? "已选择 " + files.length + " 个文件" : files[0]?.name || placeholder;
    };
  }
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
        try {
          response = await api("import", "POST", data);
        } catch (err) {
          if (!err.details?.batch_id) throw err;
          response = err.details;
        }
      }
      // 关闭本次操作的弹窗，不影响用户等待期间打开的其他面板。
      if (submitBtn.isConnected) await closeBox();
      if (response.batch_id) showReceipt(response);
      else toast("已接入 " + response.inserted + " 条记录");
      if (response.inserted) await onReset?.();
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
    `<p>记录有效期为入库后 ${state.cfg.days} 天。正式库在启动时及每 10 分钟检查到期记录。以下为最近 100 次变动。</p><div class="row"><button id="expire">标记到期失效</button></div>` +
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
        await closeBox();
        await onReload();
        toast("已标记 " + r.expired + " 条失效记录");
      }
    }),
  );
}

export function openHelp() {
  openBox(
    "使用说明",
    `<p>在总览点击地区或地图标记打开区域档案，数字表示报送条数。按 / 搜索区划、编码或指标，点击日期柱筛选发生日。“全部灾情”保留其他条件。默认查看有效记录，通过状态筛选可查看失效或归档记录。</p><p>区域档案显示同一位置分组的最近记录；按区划查找会将关键词改为该 12 位区划码。区县参考点只用于粗略定位。范围来自录入的半径，模拟数据仅供演示。</p><p>接入数据时可以上传表格和原件，也可在文字接入、详情中补录坐标。正式库与演示库分开保存，演练可使用 <code>python -m mshd --demo</code> 启动。</p><p>每 30 秒刷新。记录有效期为入库后 ${state.cfg.days} 天。</p><a href="/static/map-sources.txt" target="_blank">底图来源与使用说明</a> · <a href="/static/terrain/sources.txt" target="_blank" rel="noopener">地形数据来源</a>`,
  );
}
