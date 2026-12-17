"use strict";
const atlas = (function () {
  let map,
    data,
    base,
    selection,
    matches = [],
    lastQuery,
    request = 0,
    markers,
    overlays,
    all = false,
    userMoved = false,
    fitting = false;
  const rad = Math.PI / 180;
  const get = (id) => document.getElementById(id);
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
    const labels = Object.entries(source.centers).map(([code, [name, x, y]]) => ({
      name,
      level: code.length,
      p: project(x, y),
    }));
    labels.sort((a, b) => a.level - b.level);
    for (const [name, x, y] of source.water) labels.push({ name, level: 8, p: project(x, y) });
    return { layers, labels, centers: source.centers };
  }
  function paint() {
    if (!map || !data || !get("map").clientWidth) return;
    const size = map.getSize(),
      zoom = map.getZoom(),
      scale = 2 ** zoom,
      ratio = Math.min(2, devicePixelRatio);
    const origin = map.getPixelBounds().min;
    const bounds = L.bounds(origin.divideBy(scale), origin.add(size).divideBy(scale));
    const ctx = base.getContext("2d");
    base.width = size.x * ratio;
    base.height = size.y * ratio;
    ctx.setTransform(ratio * scale, 0, 0, ratio * scale, -origin.x * ratio, -origin.y * ratio);
    ctx.lineJoin = "round";
    function draw(key, color, width, fill) {
      ctx.lineWidth = width / scale;
      ctx.strokeStyle = color;
      if (fill) ctx.fillStyle = fill;
      for (const item of data.layers[key]) {
        if (!bounds.intersects(item.bounds)) continue;
        if (fill) ctx.fill(item.path);
        ctx.stroke(item.path);
      }
    }
    draw("provinces", "#c1c9bf", 1.2, "#f7f6ee");
    if (zoom >= 7) {
      ctx.setLineDash([4 / scale, 3 / scale]);
      draw("districts", "#bebcba", 0.9);
      ctx.setLineDash([]);
    }
    if (zoom >= 6) draw("cities", "#bca9dc", 1.3);
    draw("lakes", "#89c7ec", 1, "#b7def2");
    draw("rivers", "#8cc8ed", zoom >= 8 ? 1.6 : 0.9);
    if (zoom >= 6) {
      draw("roads", "#ebcca1", zoom >= 8 ? 2.6 : 1.2);
      if (zoom >= 8) draw("roads", "#fff5d6", 1.1);
    }
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    // 按地名层级保留可读空间，防止城市密集处文字重叠。
    const boxes = [],
      waters = new Set();
    for (const { name, p, level } of data.labels) {
      if (
        (level === 2 && zoom >= 7) ||
        (level === 4 && zoom < 5) ||
        (level === 6 && zoom < 7) ||
        (level === 8 && zoom < 7) ||
        !bounds.contains(p)
      )
        continue;
      const { x, y } = p.multiplyBy(scale).subtract(origin);
      const large = level === 2;
      ctx.font = large
        ? "bold 14px 'Microsoft YaHei', sans-serif"
        : "12px 'Microsoft YaHei', sans-serif";
      const width = ctx.measureText(name).width;
      const box = L.bounds([x - 5, y - 14], [x + width + 12, y + 12]);
      if (boxes.some((b) => b.intersects(box))) continue;
      if (level === 8) {
        if (waters.has(name)) continue;
        waters.add(name);
      }
      boxes.push(box);
      ctx.fillStyle = level === 8 ? "#2875ad" : large ? "#697d83" : "#53606b";
      ctx.strokeStyle = "white";
      ctx.lineWidth = 3;
      ctx.strokeText(name, x + 6, y + 4);
      ctx.fillText(name, x + 6, y + 4);
      if (level !== 8) ctx.fillRect(x - 1, y - 1, 3, 3);
    }
  }
  function build() {
    map = L.map("map", {
      attributionControl: false,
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
    base = document.createElement("canvas");
    base.className = "basemap";
    get("map").prepend(base);
    markers = L.layerGroup().addTo(map);
    overlays = L.layerGroup().addTo(map);
    L.control.scale({ imperial: false }).addTo(map);
    L.control
      .attribution({ prefix: false })
      .addAttribution(
        '<a href="/static/map-sources.txt" target="_blank">AreaCity · Natural Earth · Leaflet</a>',
      )
      .addTo(map);
    let frame;
    map.on("dragstart zoomstart", () => {
      if (!fitting) userMoved = true;
    });
    map.on("move resize zoomend", () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(paint);
    });
    const observer = new ResizeObserver(() => {
      if (get("map").clientWidth) {
        map.invalidateSize();
        if (!userMoved) frameMap();
        paint();
      }
    });
    observer.observe(get("map"));
    get("overview").onclick = () => {
      all = true;
      userMoved = false;
      renderMap();
      frameMap();
    };
    get("refocus").onclick = () => {
      all = false;
      userMoved = false;
      renderMap();
      frameMap();
    };
    get("places").onclick = (e) => {
      const b = e.target.closest("button");
      if (b) {
        select(matches[Number(b.dataset.point)]);
        get("geoView").scrollTop = 0;
      }
    };
  }
  // 给定起点、方位和公里数，求球面终点。经度保持在起点所在的连续世界内。
  function endpoint([lat, lon], bearing, km) {
    const a = lat * rad,
      b = bearing * rad,
      d = km / 6371;
    const y = Math.asin(Math.sin(a) * Math.cos(d) + Math.cos(a) * Math.sin(d) * Math.cos(b));
    const x = Math.atan2(
      Math.sin(b) * Math.sin(d) * Math.cos(a),
      Math.cos(d) - Math.sin(a) * Math.sin(y),
    );
    return [y / rad, lon + x / rad];
  }
  function frameMap() {
    if (!map || !get("map").clientWidth) return;
    fitting = true;
    try {
      map.invalidateSize();
      if (!selection?.center && !all) {
        map.setView([35, 104], 4);
        return;
      }
      const targets = all ? matches.filter((p) => p.center) : [selection];
      if (!targets.length) {
        map.setView([35, 104], 4);
        return;
      }
      const bounds = L.latLngBounds([]);
      for (const p of targets) {
        bounds.extend(p.center);
        const r = p.radii.at(-1);
        if (r) for (let a = 0; a < 360; a += 10) bounds.extend(endpoint(p.center, a, r));
      }
      map.fitBounds(bounds, {
        maxZoom: targets.some((m) => m.radii.length) ? 13 : 9,
        padding: [42, 54],
        animate: false,
      });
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
    const county = data.centers[p.region.slice(0, 6)];
    const matched = county && p.location.split(" ").includes(county[0]);
    const center = p.lon != null ? [p.lat, p.lon] : matched ? [county[2], county[1]] : null;
    return {
      ...p,
      center,
      name: p.location.split(" ")[2] || p.location,
      district: p.location
        .split(" ")
        .slice(1, 3)
        .filter((x) => x !== "市辖区")
        .join(" · "),
    };
  }
  function renderMap() {
    markers.clearLayers();
    overlays.clearLayers();
    const p = selection;
    const total = matches.reduce((s, m) => s + m.n, 0);
    const missing = matches.reduce((s, m) => s + (m.center ? 0 : m.n), 0);
    get("located").textContent = `${total - missing} 条已定位 · ${missing} 条未定位`;
    get("refocus").disabled = !p?.center;
    get("overview").disabled = missing === total;
    get("key").innerHTML = p?.center
      ? `<span class="pointKey"></span>位置${p.radii.length ? '<span class="areaKey"></span>' + describe(p) : " · " + describe(p)}`
      : "";
    get("focusInfo").innerHTML = p
      ? `<div class="locationName"><strong>${esc(p.name)}</strong><span>${describe(p)}</span></div>
  <p>${esc(p.location)}</p>
  <div class="kv"><span>最近发生时间</span><b>${p.occurred}</b></div>
  <div class="kv"><span>来源</span><b>${esc(p.origin)}</b></div>
  <div class="kv"><span>指标</span><b>${esc(p.subtype)} · ${esc(p.metric)}</b></div>
  ${p.center ? `<div class="kv"><span>${p.lon == null ? "参考位置" : "中心位置"}</span><b>${p.center[1].toFixed(4)}°, ${p.center[0].toFixed(4)}°</b></div>` : ""}
  <div class="kv"><span>范围半径</span><b>${p.radii.length ? p.radii.join(" / ") + " 千米" : "未提供"}</b></div>
  ${p.radii.length ? `<div class="kv"><span>外圈覆盖面积</span><b>约 ${(4 * Math.PI * 6371 ** 2 * Math.sin(p.radii.at(-1) / 12742) ** 2).toLocaleString("zh-CN", { maximumSignificantDigits: 5 })} 平方千米</b></div>` : ""}
  <div class="row"><b>${p.n} 条报送</b><span class="space"></span><button id="mapDetail" class="link">查看详情 ›</button></div>`
      : "<p>当前条件下没有灾情记录</p>";
    if (p) get("mapDetail").onclick = () => detail(p.id);
    get("places").innerHTML = matches
      .map((m, i) => {
        const city = m.location.split(" ")[1];
        const title = city ? m.name + " · " + city : m.name;
        return `<button data-point="${i}" class="${m === p ? "active" : ""}">${icon("pin", 16)}<span title="${esc(m.location)}">${esc(title)}</span><small>${describe(m)}</small><b>${m.n}</b></button>`;
      })
      .join("");
    for (const m of matches) {
      if (!m.center) continue;
      const active = m === p;
      const point = L.divIcon({
        className: "geoPoint",
        html: `<span class="${active ? "selected" : ""}">${m.n}</span>`,
        iconSize: [28, 28],
      });
      const title = `${m.district} · ${m.n} 条 · ${describe(m)}`;
      L.marker(m.center, { icon: point, title, zIndexOffset: active ? 1000 : 0 })
        .bindTooltip(esc(title))
        .on("click", () => select(m))
        .addTo(markers);
    }
    // 全览仅画各组最外圈，远距离时避免三层标注重叠。
    if (all) {
      for (const m of matches) {
        if (!m.center || !m.radii.length) continue;
        const radius = m.radii.at(-1);
        const points = Array.from({ length: 60 }, (_, i) => endpoint(m.center, i * 6, radius));
        L.polygon(points, {
          className: "extent",
          color: "#df454b",
          weight: 1.5,
          fillOpacity: 0.18,
          interactive: false,
        }).addTo(overlays);
      }
      get("key").innerHTML =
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
        color: "#dd3d44",
        weight: 1.4,
        fillColor: "#f54848",
        fillOpacity: j === 0 ? 0.26 : 0.15,
        interactive: false,
      }).addTo(overlays);
      const dest = endpoint(p.center, [50, 155, 284][j], radius);
      L.polyline([p.center, dest], {
        color: "#ac2433",
        weight: 1.4,
        dashArray: "4 3",
        interactive: false,
      }).addTo(overlays);
      L.marker(dest, {
        interactive: false,
        icon: L.divIcon({ className: "km", iconSize: [70, 21], html: `${radius} km` }),
      }).addTo(overlays);
    }
  }
  function select(p) {
    selection = p;
    all = false;
    userMoved = false;
    renderMap();
    frameMap();
  }
  async function show(points, query) {
    const id = ++request;
    if (!data) {
      try {
        const response = await fetch("/static/atlas.json");
        if (!response.ok) throw new Error("HTTP " + response.status);
        data = prepare(await response.json());
      } catch (e) {
        get("focusInfo").textContent = "底图读取失败，请核对 static/atlas.json 后刷新";
        return;
      }
    }
    if (id !== request || get("geoView").hidden) return;
    if (!map) build();
    map.invalidateSize();
    matches = points.map(locate);
    const old = matches.find((m) => m.id === selection?.id);
    const retain =
      old &&
      query === lastQuery &&
      JSON.stringify(old.center) === JSON.stringify(selection.center) &&
      String(old.radii) === String(selection.radii);
    selection = retain
      ? old
      : matches.find((m) => m.radii.length) || matches.find((m) => m.center) || matches[0];
    lastQuery = query;
    if (!retain) {
      all = false;
      userMoved = false;
    }
    renderMap();
    if (!retain) {
      frameMap();
    }
    paint();
  }
  return { show };
})();
