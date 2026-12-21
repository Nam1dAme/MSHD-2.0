import { api, toast } from "./api.js";
import { $, esc } from "./state.js";

export async function attachSources(map) {
  try {
    const { points, stored } = await api("reference/overview");
    $("sources").hidden = false;
    const dots = $("dots"), scope = $("scope");
    const layer = L.layerGroup().addTo(map);
    function syncLayer() {
      if (document.body.dataset.view === "home") layer.addTo(map);
      else layer.remove();
    }
    new MutationObserver(syncLayer).observe(document.body, { attributes: true, attributeFilter: ["data-view"] });
    syncLayer();
    const renderer = L.canvas({ padding: 0.3 });
    function draw(focus) {
      layer.clearLayers();
      const rows = points.filter((p) => !scope.value || p.collection === scope.value);
      $("dotCount").textContent = rows.length;
      if (!dots.checked) return;
      for (const p of rows) {
        const wc = p.collection === "wenchuan";
        L.circleMarker([+p.latitude, +p.longitude], {
          renderer, radius: Math.max(3, Number(p.mag) * 1.3 - 2),
          color: wc ? "#b84418" : "#6542ad", weight: 1, fillOpacity: 0.48,
        }).bindPopup(() => `<b>${wc ? "汶川" : "玛多"}范围 · M ${esc(p.mag)} ${esc(p.magType)}</b>
          <br>${esc(p.time)}<br>深度 ${esc(p.depth)} km · ${esc(p.latitude)}, ${esc(p.longitude)}
          <br><a href="${esc(p.source_url)}" target="_blank" rel="noopener noreferrer">USGS · ${esc(p.id)} ↗</a>`).addTo(layer);
      }
      if (focus && rows.length) map.fitBounds(rows.map((p) => [+p.latitude, +p.longitude]), {
        paddingTopLeft: [40, 90], paddingBottomRight: [50, 150], maxZoom: 9, animate: false,
      });
    }
    dots.checked = stored;
    dots.onchange = () => draw(true);
    scope.onchange = () => { dots.checked = true; draw(true); };
    draw(false);
  } catch (e) {
    toast("参考资料加载失败：" + e.message);
  }
}
