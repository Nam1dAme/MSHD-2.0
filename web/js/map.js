/**
 * 离线矢量底图（HTML5 Canvas 2D）与 Leaflet 灾情点位/多层影响范围叠层。
 */

import { $, esc, icon, state, dismiss } from "./state.js";

import { attachSources } from "./materials.js";

export function createAtlas({ onOpenDetail, onRegion, onSearch }) {
  let map;
  let data;
  let base;
  let selection;
  let matches = [];
  let lastQuery;
  let lastView;
  let lastPoints;
  let framedSize;
  let pending;
  let frame;
  let flying = false;
  const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const relief = new Image();
  const detail = new Image();
  const decoded = new Set();
  for (const image of [relief, detail]) {
    image.decoding = "async";
    image.onerror = () => {
      $("mapError").hidden = !$("terrain").checked;
      $("mapError").textContent =
        image === relief || !decoded.has(relief)
          ? "地形图层暂不可用，已保留矢量底图"
          : "精细地形暂不可用，已保留基础地形";
    };
    // onload 仅说明文件已经到达。先异步解码，避免首次 drawImage 阻塞平移。
    image.onload = async () => {
      try {
        await image.decode();
        decoded.add(image);
        schedulePaint();
      } catch {
        image.onerror();
      }
    };
  }
  let request = 0;
  let markers;
  let overlays;
  let all = false;
  let userMoved = false;
  let fitting = false;

  const rad = Math.PI / 180;

  // 每条线只投影一次，平移时先按包围盒排除视口外几何。
  function prepare(source) {
    const project = (x, y) => L.CRS.EPSG3857.latLngToPoint(L.latLng(y, x), 0);
    const layers = {};
    for (const key of ["provinces", "cities", "districts", "lakes", "rivers", "roads"]) {
      layers[key] = source[key].map((coords) => {
        const bounds = L.bounds([]);
        const path = new Path2D();
        for (let i = 0; i < coords.length; i += 2) {
          const p = project(coords[i], coords[i + 1]);
          bounds.extend(p);
          if (i) path.lineTo(p.x, p.y);
          else path.moveTo(p.x, p.y);
        }
        return { bounds, path };
      });
    }
    const labels = [
      ...Object.entries(source.centers).map(([code, [name, x, y]]) => ({
        name,
        p: project(x, y),
        level: code.length,
      })),
      ...source.water.map(([name, x, y]) => ({ name, p: project(x, y), level: 8 })),
    ];
    return { centers: source.centers, layers, labels };
  }

  function schedulePaint() {
    frame ??= requestAnimationFrame(() => paint());
  }

  function paint(moving = false) {
    cancelAnimationFrame(frame);
    frame = undefined;
    if (!map || !data || !$("map").clientWidth) return;
    const size = map.getSize();
    const dpr = Math.min(devicePixelRatio || 1, 2);
    if (base.width !== Math.round(size.x * dpr) || base.height !== Math.round(size.y * dpr)) {
      base.width = Math.round(size.x * dpr);
      base.height = Math.round(size.y * dpr);
    }
    const ctx = base.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = "#e2ecf2";
    ctx.fillRect(0, 0, size.x, size.y);

    const zoom = map.getZoom();
    const scale = Math.pow(2, zoom);
    const origin = map.getPixelOrigin().add(map.containerPointToLayerPoint([0, 0]));
    const bounds = L.bounds(origin.divideBy(scale), origin.add(size).divideBy(scale));

    function draw(key, stroke, width, fill) {
      ctx.save();
      ctx.translate(-origin.x, -origin.y);
      ctx.scale(scale, scale);
      ctx.strokeStyle = stroke;
      ctx.lineWidth = width / scale;
      ctx.lineJoin = "round";
      ctx.lineCap = "round";
      if (fill) ctx.fillStyle = fill;
      for (const item of data.layers[key]) {
        if (!bounds.intersects(item.bounds)) continue;
        if (fill) ctx.fill(item.path);
        ctx.stroke(item.path);
      }
      ctx.restore();
    }

    draw("provinces", "#c6d0d5", 1, "#f6f7f5");
    // Web Mercator z0 像素范围与 scripts/terrain.py 使用的原始瓦片边界一致。
    if ($("terrain").checked) {
      ctx.imageSmoothingQuality = moving ? "low" : "high";
      function terrain(image, file, x, y, w, h) {
        if (!bounds.intersects(L.bounds([x, y], [x + w, y + h]))) return;
        if (!image.src) image.src = "/static/terrain/" + file + ".webp";
        if (decoded.has(image)) {
          ctx.drawImage(image, x * scale - origin.x, y * scale - origin.y, w * scale, h * scale);
        }
      }
      terrain(relief, "relief", 176, 80, 52, 44);
      if (zoom >= 7.25) terrain(detail, "detail", 195, 100, 9, 6.5);
    }
    const textured = $("terrain").checked && decoded.has(relief);
    base.dataset.terrain = textured ? "ready" : "vector";
    draw("provinces", textured ? "#6565774f" : "#b7bfcc", 1);
    if (zoom >= 5.5) draw("cities", textured ? "#696b7630" : "#d5dce4", 0.85);
    if (zoom >= 7.5) draw("districts", "#8588984a", 0.7);
    draw("lakes", "#84b2ca", 0.85, "#96bfd5");
    if (zoom >= 4.5) draw("rivers", "#7bafcdda", zoom >= 7 ? 1.4 : 0.9);
    if ($("roads").checked && zoom >= 5.5) {
      draw("roads", "#ffffffcc", zoom >= 8 ? 3.4 : 2.4);
      draw("roads", "#dcb47d", zoom >= 8 ? 1.5 : 1);
    }
    if (!$("labels").checked) return;
    // 地名放在最后。用控件真实尺寸避让，折叠时间轴、展开筛选后也适用。
    const viewport = base.getBoundingClientRect();
    const boxes = [];
    const controls =
      ".mapSearch,.mapBar,#layerMenu,.leaflet-control,#timeline,#key,.km,.geoPoint,.geoPoint b";
    for (const element of $("geoView").querySelectorAll(controls)) {
      const rect = element.getBoundingClientRect();
      if (!rect.width || !rect.height) continue;
      boxes.push(
        L.bounds(
          [rect.left - viewport.left - 4, rect.top - viewport.top - 4],
          [rect.right - viewport.left + 4, rect.bottom - viewport.top + 4],
        ),
      );
    }
    const compact = size.x < 540;
    const visible = L.bounds([4, 4], [size.x - 4, size.y - 4]);
    ctx.lineJoin = "round";
    const waters = new Set();
    for (const { name, p, level } of data.labels) {
      if (
        (level === 2 && zoom >= 7) ||
        (level === 4 && zoom < 5.25) ||
        (level === 6 && zoom < 7.75) ||
        (level === 8 && zoom < 7) ||
        !bounds.contains(p)
      )
        continue;
      const { x, y } = p.multiplyBy(scale).subtract(origin);
      const large = level === 2;
      const water = level === 8;
      const fontSize = large ? (compact ? 12 : 14) : compact ? 11 : 12;
      ctx.font = `${large ? 500 : 400} ${fontSize}px "PingFang SC","Microsoft YaHei","Noto Sans CJK SC",sans-serif`;
      const width = ctx.measureText(name).width;
      const gap = level === 4 && zoom < 7 ? 27 : 7;
      const tx = Math.round(x + 6);
      const ty = Math.round(y + fontSize * 0.36);
      const box = L.bounds([tx - 9, ty - fontSize - 2], [tx + width + 2, ty + 4]);
      if (!visible.contains(box) || boxes.some((b) => b.intersects(box))) continue;
      if (water) {
        if (waters.has(name)) continue;
        waters.add(name);
      }
      boxes.push(L.bounds([box.min.x - gap, box.min.y - 10], [box.max.x + gap, box.max.y + 10]));
      ctx.fillStyle = water ? "#27678e" : large ? "#4e605b" : "#4d5a5b";
      ctx.strokeStyle = "#ffffffe0";
      ctx.lineWidth = 2.4;
      ctx.strokeText(name, tx, ty);
      ctx.fillText(name, tx, ty);
      if (!water && !large) {
        ctx.beginPath();
        ctx.arc(x, y, 1.65, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }

  function build() {
    map = L.map("map", {
      attributionControl: false,
      zoomControl: false,
      zoomAnimation: false,
      fadeAnimation: false,
      markerZoomAnimation: false,
      minZoom: 1,
      maxZoom: 13,
      zoomSnap: 0.25,
      maxBounds: [
        [-86, -210],
        [86, 210],
      ],
    }).setView([35, 104], 5);
    attachSources(map);
    base = document.createElement("canvas");
    base.className = "basemap";
    $("map").prepend(base);
    markers = L.layerGroup().addTo(map);
    overlays = L.layerGroup().addTo(map);
    L.control.zoom({ position: "topright", zoomInTitle: "放大", zoomOutTitle: "缩小" }).addTo(map);
    L.control.scale({ imperial: false }).addTo(map);
    L.control
      .attribution({ prefix: false })
      .addAttribution(
        '<a href="/static/map-sources.txt" target="_blank">AreaCity · Natural Earth · Leaflet</a> · <a href="/static/terrain/sources.txt" target="_blank" rel="noopener">Mapzen · USGS · NOAA</a>',
      )
      .addTo(map);

    map.on("dragstart zoomstart", () => {
      if (!fitting) {
        userMoved = true;
        flying = false;
      }
    });
    // Leaflet 已在其动画帧内提交点位与矢量变换。再排一帧会让底图落后。
    map.on("move", () => paint(true));
    map.on("moveend", () => {
      flying = false;
      schedulePaint();
    });
    reduceMotion.addEventListener("change", () => {
      if (reduceMotion.matches && flying) frameMap();
    });
    const observer = new ResizeObserver(() => {
      if (!$("map").clientWidth) {
        if (flying) {
          map.stop();
          flying = false;
          lastView = null;
        }
        return;
      }
      map.invalidateSize();
      if (!userMoved && !map.getSize().equals(framedSize)) frameMap();
      schedulePaint();
    });
    observer.observe($("map"));
    const controlsObserver = new ResizeObserver(schedulePaint);
    for (const el of $("geoView").querySelectorAll(".mapSearch,#timeline,#key,#layerMenu"))
      controlsObserver.observe(el);
    function openLayers(open) {
      $("layerMenu").hidden = !open;
      $("layers").setAttribute("aria-expanded", String(open));
    }
    $("layers").onclick = () => openLayers($("layerMenu").hidden);
    $("layerMenu").onkeydown = (e) => {
      if (e.key === "Escape") {
        e.preventDefault();
        openLayers(false);
        $("layers").focus({ preventScroll: true });
      }
    };
    for (const event of ["pointerdown", "focusin"])
      document.addEventListener(event, (e) => {
        if (!$("layerMenu").hidden && !e.target.closest("#layers,#layerMenu")) openLayers(false);
      });
    $("layerMenu").onchange = (e) => {
      if ($("mapError").textContent) $("mapError").hidden = !$("terrain").checked;
      if (e.target === $("ranges")) renderRanges();
      paint();
    };
    $("overview").onclick = () => {
      if (!all) {
        all = true;
        renderRanges();
      }
      userMoved = false;
      frameMap(true);
    };
    $("refocus").onclick = () => select(selection);
    for (const event of ["mouseover", "mouseout", "focusin", "focusout"]) {
      $("places").addEventListener(event, (e) => {
        const row = e.target.closest("[data-point]");
        if (!row || row.contains(e.relatedTarget)) return;
        const point = matches[Number(row.dataset.point)];
        point.marker
          ?.getElement()
          ?.classList.toggle("linked", event === "mouseover" || event === "focusin");
      });
    }
    $("places").onclick = (e) => {
      const b = e.target.closest("button");
      if (b) {
        select(matches[Number(b.dataset.point)]);
        $("geoView").scrollTop = 0;
      }
    };
  }

  // 给定起点、方位和公里数，求球面终点。
  function endpoint([lat, lon], bearing, km) {
    const a = lat * rad;
    const b = bearing * rad;
    const d = km / 6371;
    const y = Math.asin(Math.sin(a) * Math.cos(d) + Math.cos(a) * Math.sin(d) * Math.cos(b));
    const x = Math.atan2(
      Math.sin(b) * Math.sin(d) * Math.cos(a),
      Math.cos(d) - Math.sin(a) * Math.sin(y),
    );
    return [y / rad, lon + x / rad];
  }

  function frameMap(animate = false) {
    if (!map || !$("map").clientWidth) return;
    fitting = true;
    try {
      map.invalidateSize();
      framedSize = map.getSize();
      const targets = all ? matches.filter((p) => p.center) : selection?.center ? [selection] : [];
      if (!targets.length) {
        map.setView([34, 103], map.getSize().x < 600 ? 4 : 5, { animate: false });
        return;
      }
      const bounds = L.latLngBounds([]);
      for (const p of targets) {
        bounds.extend(p.center);
        const r = p.radii.at(-1);
        if (r) for (let a = 0; a < 360; a += 10) bounds.extend(endpoint(p.center, a, r));
      }
      const home = state.view === "home";
      const topLeft = L.point(44, home ? 94 : 70);
      const bottomRight = L.point(
        map.getSize().x < 600 ? 71 : 75,
        home ? ($("trend").hidden ? 110 : 193) : 68,
      );
      const zoom = Math.min(
        targets.some((p) => p.radii.length) ? 13 : 9,
        map.getBoundsZoom(bounds, false, topLeft.add(bottomRight)),
      );
      // 与 fitBounds 一致的留白，按屏幕像素忽略四舍五入产生的微小位移。
      const destination = map
        .project(bounds.getSouthWest(), zoom)
        .add(map.project(bounds.getNorthEast(), zoom))
        .add(bottomRight.subtract(topLeft))
        .divideBy(2);
      const distance = map.project(map.getCenter(), zoom).distanceTo(destination);
      if (!flying && zoom === map.getZoom() && distance < 1.5) return;
      const center = map.unproject(destination, zoom);
      // flyTo 会在当前位置接替上一次飞行，避免先 stop 再吸附到整数级缩放。
      flying = animate && !reduceMotion.matches && L.Browser.any3d;
      if (flying) map.flyTo(center, zoom, { duration: 0.28 });
      else map.setView(center, zoom, { animate: false });
    } finally {
      fitting = false;
    }
  }

  function describe(p) {
    return p.simulated
      ? "模拟范围"
      : p.lon != null
        ? p.radii.length
          ? "报送范围"
          : "报送坐标"
        : p.center
          ? "区县参考点"
          : "未定位";
  }

  function locate(p) {
    const parts = p.location.split(" ");
    const keys = [p.region.slice(0, 6)];
    if (p.region.endsWith("00000000")) keys.push(p.region.slice(0, 4));
    if (p.region.endsWith("0000000000")) keys.push(p.region.slice(0, 2));
    let ref = null;
    for (const k of keys) {
      const hit = data.centers[k];
      if (hit && parts.includes(hit[0])) {
        ref = hit;
        break;
      }
    }
    const center = p.lon != null ? [p.lat, p.lon] : ref ? [ref[2], ref[1]] : null;
    return {
      ...p,
      center,
      name: parts[3] || parts[2] || parts[1] || p.location,
      district:
        parts
          .slice(1, 3)
          .filter((x) => x !== "市辖区")
          .join(" · ") || parts[0],
    };
  }

  function renderSelection() {
    const p = selection;
    const total = matches.reduce((s, m) => s + m.n, 0);
    const missing = matches.reduce((s, m) => s + (m.center ? 0 : m.n), 0);
    const approx = matches.reduce((n, m) => n + (m.lon == null && m.center ? m.n : 0), 0);
    const home = state.view === "home";
    $("located").textContent = total
      ? `${total - missing} 条已定位 · ${missing} 条未定位${approx ? " · 含 " + approx + " 条区县参考" : ""}`
      : "";
    $("refocus").disabled = !p?.center;
    $("overview").disabled = missing === total;
    $("focusInfo").innerHTML = p
      ? `
      <div class="locationName"><h1>${esc(p.name)}</h1><span>${describe(p)}</span></div>
      <p>${esc(p.location)}</p>
      <div class="kv"><span>报送记录</span><b>${p.n} 条</b></div>
      ${p.center ? `<div class="kv"><span>${p.lon == null ? "参考位置" : "中心位置"}</span><b>${p.center[1].toFixed(4)}° · ${p.center[0].toFixed(4)}°</b></div>` : ""}
      ${
        p.radii.length
          ? `<div class="kv"><span>范围半径</span><b>${p.radii.join(" / ")} 千米</b></div>
      <div class="kv"><span>外圈覆盖面积</span><b>约 ${(4 * Math.PI * 6371 ** 2 * Math.sin(p.radii.at(-1) / 12742) ** 2).toLocaleString("zh-CN", { maximumSignificantDigits: 5 })} 平方千米</b></div>`
          : ""
      }
      <div class="recent"><div class="row"><h3>最近发生的报送</h3><button id="mapDetail" class="link">查看详情 ${icon("next", 13)}</button></div>
      <p>${p.occurred}</p>
      <div>${esc(p.subtype)} · ${esc(p.metric)}</div>
      <small>${esc(p.origin)}</small></div>
      <button class="btn" id="areaReports">${icon("list", 16)}按区划查报送</button>`
      : "<p>当前条件下没有灾情记录</p>";
    if (p) {
      $("mapDetail").onclick = () => onOpenDetail(p.id);
      $("areaReports").onclick = () => onSearch(p.region);
    }
    for (const item of matches) {
      const active = !home && item === p;
      item.row.classList.toggle("active", active);
      item.row.setAttribute("aria-current", String(active));
      const where = item.location.split(" ");
      const title = where
        .slice(0, 2)
        .filter((x) => x !== "市辖区")
        .join(" · ");
      item.row.querySelector("small").textContent = !item.center
        ? "未定位"
        : home
          ? where[0]
          : title;
      if (!item.marker) continue;
      const el = item.marker.getElement();
      el.setAttribute("aria-current", String(active));
      el.querySelector("span").classList.toggle("selected", active);
      item.marker.setZIndexOffset(active ? 1000 : 0);
    }
  }

  // 点位与列表共用一次绑定。选中地区、展开图层都不重建 DOM，以保留键盘焦点。
  function renderPoints() {
    markers.clearLayers();
    $("places").innerHTML =
      matches
        .map((m, i) => {
          return `<button data-point="${i}" title="${esc(m.location + " · " + describe(m))}">${icon("pin", 16)}<span>${esc(m.name)}</span><small></small><b>${m.n.toLocaleString()}</b></button>`;
        })
        .join("") ||
      `<p class="emptyArea">${state.filter ? "没有匹配的地区，请调整筛选条件" : "接入报送后可在地图查看分布"}</p>`;
    const captions = matches.length <= 16;
    const rows = $("places").querySelectorAll("button");

    for (const [index, m] of matches.entries()) {
      m.row = rows[index];
      if (!m.center) continue;
      const diameter = Math.max(
        30,
        Math.min(42, 26 + Math.round(Math.sqrt(m.n) * 2)),
        String(m.n).length * 9 + 14,
      );
      const city = m.location.split(" ")[1];
      const label = m.name.endsWith("区") && city?.endsWith("市") ? city : m.name;
      const point = L.divIcon({
        className: "geoPoint",
        html: `<span class="${m.lon == null ? "approx" : ""}">${m.n}</span>${captions ? `<b>${esc(label)}</b>` : ""}`,
        iconSize: [diameter, diameter],
      });
      const title = `${m.district} · ${m.n} 条 · ${describe(m)}`;
      m.marker = L.marker(m.center, {
        icon: point,
        alt: title,
        title,
      })
        .bindTooltip(esc(title), { direction: "top", offset: [0, -diameter / 2] })
        .on("click", () => select(m))
        .addTo(markers);
      const el = m.marker.getElement();
      el.setAttribute("aria-label", title);
      el.onkeydown = (e) => {
        if (e.key !== "Enter" && e.key !== " ") return;
        e.preventDefault();
        if (!e.repeat) select(m);
      };
      const linkRow = () => m.row.classList.toggle("linked", el.matches(":hover,:focus-visible"));
      for (const event of ["mouseenter", "mouseleave", "focus", "blur"])
        el.addEventListener(event, linkRow);
    }
  }

  function renderRanges() {
    overlays.clearLayers();
    const p = selection;
    const home = state.view === "home";
    $("key").classList.toggle(
      "simulated",
      all ? matches.some((m) => m.simulated) : Boolean(p?.simulated),
    );
    $("key").innerHTML =
      !home && p?.center
        ? `<span class="pointKey"></span>${p.lon == null ? "区县参考点" : "报送位置"}${p.radii.length && $("ranges").checked ? '<span class="areaKey"></span>' + describe(p) : ""}`
        : "";
    if (home || !$("ranges").checked) return;
    if (all) {
      for (const m of matches) {
        if (!m.center || !m.radii.length) continue;
        const radius = m.radii.at(-1);
        const points = Array.from({ length: 60 }, (_, i) => endpoint(m.center, i * 6, radius));
        L.polygon(points, {
          className: "extent",
          color: m.simulated ? "#a25e35" : "#b9503c",
          dashArray: m.simulated ? "5 4" : null,
          weight: 1.5,
          fillOpacity: m.simulated ? 0.055 : 0.12,
          interactive: false,
        }).addTo(overlays);
      }
      $("key").innerHTML =
        '<span class="pointKey"></span>位置' +
        (matches.some((m) => m.radii.length) ? '<span class="areaKey"></span>各组外圈' : "");
      return;
    }
    if (!p?.center) return;
    for (let j = p.radii.length - 1; j >= 0; j--) {
      const radius = p.radii[j];
      const points = Array.from({ length: 120 }, (_, i) => endpoint(p.center, i * 3, radius));
      L.polygon(points, {
        className: "extent",
        smoothFactor: 0.15,
        color: p.simulated ? "#a55c34" : "#c55442",
        weight: 1.5,
        dashArray: p.simulated ? "6 4" : null,
        fillColor: p.simulated ? "#c57239" : "#eb664b",
        // 模拟范围只在最外圈着色，不通过叠加透明度暗示灾情等级。
        fillOpacity: p.simulated ? (j === p.radii.length - 1 ? 0.055 : 0) : j === 0 ? 0.2 : 0.1,
        interactive: false,
      }).addTo(overlays);
      const bearing = [50, 155, 284][j];
      const dest = endpoint(p.center, bearing, radius);
      // 标签避开中心点及其地名，短半径时用引线说明距离。
      const shift = map.getSize().x < 600 ? [38, -19] : [22, -10];
      L.polyline([p.center, dest], {
        color: p.simulated ? "#9e5b32" : "#ac2433",
        weight: 1.2,
        dashArray: "3 3",
        interactive: false,
      }).addTo(overlays);
      L.marker(dest, {
        interactive: false,
        keyboard: false,
        icon: L.divIcon({
          className: p.simulated ? "km simulated" : "km",
          iconSize: [64, 21],
          iconAnchor: j === 0 ? [32 - shift[0], 10 - shift[1]] : [32, 10],
          html: `${radius} km`,
        }),
      }).addTo(overlays);
    }
  }

  function select(p) {
    if (!p) return;
    const changed = p !== selection;
    selection = p;
    dismiss();
    if (state.view === "home") return onRegion();
    document.querySelector(".railBody").scrollTop = 0;
    if (innerWidth <= 880) window.scrollTo(0, 0);
    if (changed) renderSelection();
    if (changed || all) {
      all = false;
      renderRanges();
    }
    userMoved = false;
    frameMap(true);
    schedulePaint();
  }

  async function show(points, query) {
    const id = ++request;
    if (!data) {
      try {
        pending ??= fetch("/static/atlas.json")
          .then((r) => {
            if (!r.ok) throw Error("HTTP " + r.status);
            return r.json();
          })
          .then(prepare);
        data = await pending;
        $("mapError").hidden = true;
      } catch {
        pending = null;
        $("mapError").hidden = false;
        $("mapError").textContent = "底图读取失败，请刷新重试";
        return;
      }
    }
    if (id !== request || $("geoView").hidden) return;
    if (!map) build();
    map.invalidateSize();
    const snapshot = JSON.stringify(points);
    const updated = snapshot !== lastPoints;
    const viewChanged = lastView !== state.view;
    if (!viewChanged && query === lastQuery && !updated) return;
    if (updated) {
      matches = points.map(locate).sort((a, b) => b.n - a.n);
      renderPoints();
      lastPoints = snapshot;
    }
    // 同一地区新到的报送可改变代表记录 ID，优先按地图分组保留已选位置。
    const retained =
      query === lastQuery &&
      matches.find(
        (m) =>
          m.region === selection?.region &&
          m.lon === selection.lon &&
          m.lat === selection.lat &&
          m.simulated === selection.simulated &&
          String(m.radii) === String(selection.radii),
      );
    selection =
      retained ||
      matches.find((m) => m.radii.length) ||
      matches.find((m) => m.center) ||
      matches[0];
    if (!retained || viewChanged) {
      all = state.view === "home";
      userMoved = false;
    }
    renderSelection();
    renderRanges();
    if (!userMoved && (!retained || viewChanged || (all && updated)))
      frameMap(Boolean(lastView && viewChanged));
    lastView = state.view;
    lastQuery = query;
    schedulePaint();
  }

  return {
    show,
    refit: () => {
      if (!userMoved) frameMap();
    },
  };
}
