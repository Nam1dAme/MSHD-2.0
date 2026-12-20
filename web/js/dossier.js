/** 报送记录的阅读层。展示原字段，不从说明文字推断数值、单位或精度。 */
import { api, download, withLock } from "./api.js";
import { $, esc, icon, on, CARRIER_ICONS, CAT_ICONS } from "./state.js";

export function codePanel(r) {
  const segments = [
    ["区划", 0, 12],
    ["时间", 12, 26],
    ["来源", 26, 29],
    ["载体", 29, 30],
    ["灾情", 30, 36],
  ];
  return `<div class="codePanel">
    <div><span>一体化编码</span><button type="button" class="link" data-copy-code>${icon("copy", 15)}复制</button></div>
    <code>${segments.map(([name, start, end]) => `<span data-segment="${name}" title="${name} · 第 ${start + 1}–${end} 位">${esc(r.id.slice(start, end))}</span>`).join("")}</code>
  </div>`;
}

const stateLabels = { active: "有效", expired: "失效", archived: "归档" };

function recordMarkup(r, geoForm, canEdit, canArchive) {
  const stamp =
    r.received == null
      ? "未提供"
      : new Date(r.received * 1000).toLocaleString("zh-CN", { hour12: false });
  return `<article class="recordSheet">
    <div class="recordHead">
      <div class="recordClass">${icon(CAT_ICONS[r.category] || "file", 16)}
        ${esc(r.kind)}${icon("next", 12)}${esc(r.subtype)}
      </div>
      <h3>${esc(r.metric)}</h3>
      <div class="recordLine">${icon("pin", 16)}<span>${esc(r.location)}</span></div>
      <div class="recordLine">${icon("calendar", 16)}<span>发生于 <time>${esc(r.occurred)}</time></span></div>
      <div class="recordLine"><span>状态：${stateLabels[r.status]}</span></div>
    </div>
    <section class="statement">
      <div class="recordLabel"><label for="desc">指标数据与说明</label>
        ${canEdit ? `<button id="editStatement" class="link">${icon("edit", 14)}编辑</button>` : ""}</div>
      <textarea id="desc" rows="1" maxlength="2000" placeholder="未提供说明"${canEdit ? "" : " readonly"}></textarea>
    </section>
    ${r.ext ? `<section id="preview" aria-label="随附资料"></section>` : ""}
    <section class="recordSource">
      <h4>报送信息</h4>
      <dl>
        <dt>报送来源</dt><dd>${esc(r.origin)}<small>${esc(r.source_group)}</small></dd>
        <dt>载体形式</dt><dd>${icon(CARRIER_ICONS[r.carrier] || "file", 15)}${esc(r.form)}</dd>
        <dt>入库时间</dt><dd><time>${esc(stamp)}</time></dd>
      </dl>
      ${codePanel(r)}
    </section>
    ${geoForm(r.geo)}
    <section id="versionList" aria-live="polite"></section>
    </article>
    <div class="recordFoot">
      ${canArchive ? `<button class="danger link" id="del">${icon("trash", 16)}归档记录</button>` : ""}
      <button class="btn" id="versions">历史版本</button>
      <span id="recordState" role="status"></span>
      ${canEdit ? '<button id="save" class="primary">保存修改</button>' : ""}
    </div>`;
}

let objectURL;

export function releaseMedia() {
  $("content")
    .querySelectorAll("audio,video")
    .forEach((media) => {
      media.pause();
      media.removeAttribute("src");
      media.load();
    });
  if (objectURL) URL.revokeObjectURL(objectURL);
  objectURL = null;
}

async function loadAsset(r, preview) {
  const type = ["", "img", "audio", "video"][r.carrier];
  const suffix = esc(r.ext.toUpperCase());
  preview.innerHTML = `<div class="recordLabel"><h4>随附资料 · ${suffix}</h4></div>
    <div class="assetBody"><span role="status">正在读取附件…</span></div>`;
  const body = preview.querySelector(".assetBody");
  try {
    const suffix = r.status === "active" ? "" : "?status=" + encodeURIComponent(r.status);
    const blob = await api("files/" + r.id + suffix, "GET", null, true);
    if (!preview.isConnected) return;
    objectURL = URL.createObjectURL(blob);
    const url = objectURL;
    preview
      .querySelector(".recordLabel")
      .insertAdjacentHTML(
        "beforeend",
        `<button id="download" class="link">${icon("export", 15)}下载附件</button>`,
      );
    on("download", () => download(url, r.id + "." + r.ext));
    if (!type) {
      body.textContent = "请下载原始文件查看";
      return;
    }
    const media = document.createElement(type);
    if (type === "img") media.alt = r.location + " · " + r.metric;
    else {
      media.controls = true;
      media.preload = "metadata";
      media.setAttribute("aria-label", r.form + "附件");
    }
    media.onerror = () => {
      if (body.contains(media)) body.textContent = "浏览器无法预览此附件，可下载原文件查看";
    };
    body.replaceChildren(media);
    media.src = url;
  } catch (e) {
    if (!preview.isConnected) return;
    body.innerHTML = `<span role="alert">${esc(e.message)}</span><button class="link">重新读取</button>`;
    body.querySelector("button").onclick = () => loadAsset(r, preview);
  }
}

export function renderRecord(host, r, { geoForm, locationInput, closeBox, onReload, toast, canManage }) {
  const canEdit = r.status === "active" && canManage;
  const canArchive = r.status !== "archived" && canManage;
  host.innerHTML = recordMarkup(r, geoForm, canEdit, canArchive);
  const article = host.querySelector(".recordSheet");
  const desc = $("desc");
  desc.defaultValue = r.desc;
  const save = $("save");
  const remove = $("del");
  const status = $("recordState");
  const fields = Array.from(article.querySelectorAll("input,textarea"));
  if (!canEdit) fields.forEach((field) => (field.readOnly = true));
  const initial = new Map(fields.map((f) => [f, f.value]));
  const resize = () => {
    desc.classList.toggle("shortValue", desc.value.length <= 18 && !desc.value.includes("\n"));
    desc.style.height = "auto";
    desc.style.height = desc.scrollHeight + 2 + "px";
  };
  resize();
  const update = () => {
    if (!save) return;
    const dirty = fields.some((f) => f.value !== initial.get(f) || f.validity.badInput);
    status.textContent = dirty ? "尚未保存" : "";
    save.disabled = !dirty;
  };
  update();
  desc.addEventListener("input", resize);
  article.addEventListener("input", update);
  if (canEdit) on("editStatement", () => desc.focus());
  if (r.ext) loadAsset(r, $("preview"));
  const versions = $("versions");
  on("versions", withLock(versions, async () => {
    const result = await api("reports/" + r.id + "/history");
    if (!article.isConnected) return;
    $("versionList").innerHTML = `<h4>当前版本 v${result.version}</h4>` +
      result.history.map((item) =>
        `<p>v${item.version} · ${stateLabels[item.record.status]} · ${new Date(item.changed_at * 1000).toLocaleString("zh-CN")}</p><p>${esc(item.record.desc)}</p>`
      ).join("");
  }));

  const commit = async (method, data, message) => {
    if (remove) remove.disabled = true;
    if (save) save.disabled = true;
    article.inert = true;
    status.textContent = method === "PATCH" ? "正在保存…" : "正在归档…";
    try {
      await api("reports/" + r.id, method, data);
      if (article.isConnected) await closeBox();
      await onReload();
      toast(message);
    } finally {
      if (article.isConnected) {
        article.inert = false;
        if (remove) remove.disabled = false;
        update();
      }
    }
  };
  if (save) on(
    "save",
    withLock(save, async () => {
      const data = { desc: desc.value, ...locationInput() };
      await commit("PATCH", data, "已保存");
    }),
  );
  if (remove) on(
    "del",
    withLock(remove, async () => {
      if (confirm("确认归档该记录？归档记录仍可通过状态筛选查看。")) {
        await commit("DELETE", undefined, "已归档");
      }
    }),
  );
}
