import { $, esc } from "/static/js/state.js";

let map;
let pins;
let atlas;
let bounds;
let epoch = 0;

export function fit() {
  if (!bounds?.isValid()) return;
  const padding = map.getSize().x < 560 ? [32, 38] : [68, 58];
  map.fitBounds(bounds, { padding, maxZoom: 7 });
}

async function drawBase() {
  const response = await fetch("/static/atlas.json");
  if (!response.ok) throw new Error("offline map unavailable");
  const source = await response.json();
  const layers = [
    ["provinces", "#488bb6", 1.45],
    ["cities", "#295578", 0.75],
    ["rivers", "#12799a", 1.1],
  ];
  for (const [key, color, weight] of layers) {
    const lines = source[key].map((coords) => {
      const path = [];
      for (let i = 0; i < coords.length; i += 2) path.push([coords[i + 1], coords[i]]);
      return path;
    });
    L.polyline(lines, { color, weight, opacity: 0.8, interactive: false }).addTo(map);
  }
}

export async function renderMap(points, onSelect) {
  const request = ++epoch;
  if (!map) {
    map = L.map("map", { preferCanvas: true, minZoom: 3, maxZoom: 10,
      zoomSnap: 0.25, zoomAnimation: false, fadeAnimation: false }).setView([34, 103], 5);
    pins = L.layerGroup().addTo(map);
    new ResizeObserver(() => {
      if (!$("map").clientWidth) return;
      map.invalidateSize();
      fit();
    }).observe($("map"));
    map.attributionControl.addAttribution("AreaCity · Natural Earth");
  }
  map.invalidateSize();
  pins.clearLayers();
  bounds = null;
  $("pointList").replaceChildren();
  $("fit").disabled = true;
  $("mapNotice").hidden = false;
  $("mapNotice").textContent = "正在读取离线地图…";
  try {
    atlas ??= drawBase();
    await atlas;
  } catch {
    atlas = null;
    $("mapNotice").textContent = "离线地图读取失败，请检查 atlas.json 后刷新。";
    return;
  }
  if (request !== epoch) return;
  const located = points.filter((p) => Number.isFinite(p.lon) && Number.isFinite(p.lat));
  if (!located.length) {
    $("mapNotice").textContent = "缺少可用坐标，保留列表与分类统计。";
    return;
  }
  $("mapNotice").hidden = true;
  $("fit").disabled = false;
  bounds = L.latLngBounds(located.map((p) => [p.lat, p.lon]));
  fit();
  for (const point of located) {
    const parts = point.location.split(" ");
    const label = parts.length >= 3 ? parts.slice(1, 3).join(" · ") : point.location;
    const open = () => onSelect(point.id);
    const entry = document.createElement("button");
    entry.textContent = label + " · " + point.n + " 条";
    entry.onclick = open;
    $("pointList").append(entry);
    const marker = L.marker([point.lat, point.lon], {
      title: point.location + " · 查看该位置最新报送",
      icon: L.divIcon({
        className: "pin", iconSize: [38, 38],
        html: `<b>${esc(point.n)}</b><span>${esc(label)}</span>`,
      }),
    });
    marker.on("click", open).addTo(pins);
  }
}
