/** 首页仅统计报送，不把地理码和时间组合误认为独立地震。 */
import { $, esc, state } from "./state.js";

const previousCharts = new WeakMap();

/** 相同输出保留原节点。只有同一项目的柱长发生变化时才过渡，读数始终直接更新。 */
export function updateChart(host, html) {
  if (previousCharts.get(host) === html) return;
  const focused = host.contains(document.activeElement) ? document.activeElement.dataset : null;
  const before = new Map();
  if (
    host.querySelector("[data-bar]") &&
    host.offsetWidth &&
    !matchMedia("(prefers-reduced-motion: reduce)").matches
  ) {
    for (const bar of host.querySelectorAll("[data-bar]")) {
      before.set(bar.dataset.bar, bar.style.height || bar.style.width);
    }
  }
  host.innerHTML = html;
  previousCharts.set(host, html);
  if (before.size) {
    for (const bar of host.querySelectorAll("[data-bar]")) {
      const from = before.get(bar.dataset.bar);
      const axis = bar.style.height ? "height" : "width";
      const to = bar.style[axis];
      if (from && from !== to) {
        bar.animate?.({ [axis]: [from, to] }, { duration: 180, easing: "ease-out" });
      }
    }
  }
  if (focused) {
    const [key, value] = Object.entries(focused)[0] || [];
    if (key) {
      const next = [...host.querySelectorAll("button")].find((b) => b.dataset[key] === value);
      next?.focus({ preventScroll: true });
    }
  }
}

function setText(node, value) {
  if (node.textContent !== value) node.textContent = value;
}

export function renderCharts(d) {
  const { total, provinces, files } = d.summary;
  const metrics = [
    ["报送记录", total],
    ["省级区域", provinces],
    ["附件", files],
  ];
  updateChart(
    $("summary"),
    metrics
      .map(([k, v]) => `<div><strong>${v.toLocaleString()}</strong><span>${k}</span></div>`)
      .join(""),
  );
  updateChart(
    $("stats"),
    metrics.map(([k, v]) => `<div class="kv"><span>${k}</span><b>${v}</b></div>`).join(""),
  );
  const params = new URLSearchParams(state.filter);
  const carrier = params.get("carrier") || "";
  const selected = params.get("category");
  const carriers = $("carriers");
  updateChart(
    carriers,
    [["", "全部"], ...Object.entries(state.cfg.carriers)]
      .map(([k, v]) => `<button data-carrier="${esc(k)}">${esc(v)}</button>`)
      .join(""),
  );
  for (const button of carriers.children) {
    const pressed = String(button.dataset.carrier === carrier);
    if (button.getAttribute("aria-pressed") !== pressed)
      button.setAttribute("aria-pressed", pressed);
  }
  const counts = Object.fromEntries(d.kinds.map((x) => [x.label, x.n]));
  document.querySelectorAll("[data-cat]").forEach((b) => {
    const name = state.cfg.categories[b.dataset.cat];
    const n = name ? counts[name] || 0 : total;
    // 分类已筛选时，服务端只返回这一类，不能把其余类的数量误标成 0。
    setText(b.querySelector("b"), selected && b.dataset.cat !== selected ? "" : n.toLocaleString());
    const track = b.querySelector("i");
    if (track.hidden !== Boolean(selected)) track.hidden = Boolean(selected);
    const portion = (100 * n) / Math.max(total, 1) + "%";
    if (b.style.getPropertyValue("--portion") !== portion)
      b.style.setProperty("--portion", portion);
  });
  // 柱图展示有记录的日期；缺日不当作连续时间，也不补零。
  const days = d.days;
  const timeline = $("timeline");
  const hide = !days.length || state.view !== "home";
  if (timeline.hidden !== hide) timeline.hidden = hide;
  const ranges = $("ranges").parentElement;
  if (ranges.hidden !== (state.view === "home")) ranges.hidden = state.view === "home";
  if (!days.length) {
    updateChart($("trend"), "");
    return;
  }
  const start = days[0].label,
    end = days.at(-1).label;
  const caption = "最近 " + days.length + " 个有报送的发生日，点选柱条筛选日期";
  if (timeline.getAttribute("aria-label") !== caption) timeline.setAttribute("aria-label", caption);
  const max = Math.max(1, ...days.map((x) => x.n));
  const shortDate = (day) => day.replaceAll("-", ".");
  setText(
    $("dateRange"),
    start === end ? shortDate(start) : shortDate(start) + " – " + shortDate(end),
  );
  const trend = days
    .map(({ label, n }, i) => {
      const split = i && Date.parse(label) - Date.parse(days[i - 1].label) > 86400000;
      const yearChanged = i > 0 && label.slice(0, 4) !== days[i - 1].label.slice(0, 4);
      const date = yearChanged ? label.slice(0, 4) : label.slice(5).replace("-", "/");
      const title = label + " · " + n + " 条";
      const labelVisible =
        yearChanged || (i % 3 === 0 && days.length - i > 2) || i === days.length - 1;
      return `<button data-day="${esc(label)}" data-hint="${esc(title)}" aria-label="按发生日期筛选，${esc(title)}" class="${split ? "interval" : ""} ${n === max ? "peak" : ""}"><i data-bar="${esc(label)}" style="height:${Math.max(3, (n * 34) / max)}px"></i><small>${labelVisible ? esc(date) : ""}</small></button>`;
    })
    .join("");
  updateChart($("trend"), trend);
}
