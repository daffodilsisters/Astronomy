// Daffodil Sisters sky: the whole sky as one Milky Way panorama (NASA/Gaia,
// galactic coordinates), with a daffodil at the real spot of everything we've found.
(function () {
  const maps = [...document.querySelectorAll("svg.skymap")];
  maps.forEach((svg, idx) => drawSky(svg, idx));

  function drawSky(svg, idx) {
  const data = window.SKY_DATA || { deep: [] };
  const NS = "http://www.w3.org/2000/svg";
  const W = 2000, H = 1000;
  const rad = Math.PI / 180;

  function el(name, attrs, parent) {
    const e = document.createElementNS(NS, name);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    (parent || svg).appendChild(e);
    return e;
  }

  // Sky coordinates (RA hours, Dec degrees) -> galactic longitude/latitude
  const aG = 192.85948 * rad, dG = 27.12825 * rad, lN = 122.93192;
  function eq2gal(ra, dec) {
    const a = ra * 15 * rad, d = dec * rad;
    const sb = Math.sin(d) * Math.sin(dG) + Math.cos(d) * Math.cos(dG) * Math.cos(a - aG);
    const l = lN - Math.atan2(Math.cos(d) * Math.sin(a - aG),
      Math.sin(d) * Math.cos(dG) - Math.cos(d) * Math.sin(dG) * Math.cos(a - aG)) / rad;
    return [((l % 360) + 360) % 360, Math.asin(sb) / rad];
  }
  // The NASA map is centred on longitude 0, with longitude increasing to the left
  function proj(ra, dec) {
    const [l, b] = eq2gal(ra, dec);
    const lc = l > 180 ? l - 360 : l;
    return [W / 2 - lc * (W / 360), H / 2 - b * (H / 180)];
  }

  const defs = el("defs", {});
  defs.innerHTML = `<filter id="glow${idx}" x="-200%" y="-200%" width="500%" height="500%">
    <feGaussianBlur stdDeviation="6"/></filter>`;
  el("image", { href: "/milkyway.jpg", x: 0, y: 0, width: W, height: H, preserveAspectRatio: "none" });
  // optional second layer, e.g. NASA's constellation figures (white lines on black, so "screen" drops the black)
  if (svg.dataset.overlay) {
    el("image", { href: svg.dataset.overlay, x: 0, y: 0, width: W, height: H, preserveAspectRatio: "none",
      class: "overlay" });
  }

  // A little daffodil: six pale petals around a ruffled golden trumpet
  function daffodil(parent, x, y) {
    const g = el("g", { transform: `translate(${x},${y}) scale(0.6)` }, parent);
    const f = el("g", { class: "daff" }, g);
    for (let i = 0; i < 6; i++) {
      el("ellipse", { cx: 0, cy: -7, rx: 3.6, ry: 7, fill: "#fbe9a0",
        stroke: "#e9c94f", "stroke-width": 0.6, transform: `rotate(${i * 60})` }, f);
    }
    el("circle", { r: 4.6, fill: "#f2a91d", stroke: "#c9780c", "stroke-width": 0.9,
      "stroke-dasharray": "1.6 1" }, f);
    el("circle", { r: 1.8, fill: "#d9840f" }, f);
  }

  // Every object gets a small framed picture next to its daffodil, joined by a thin line.
  // Pictures are placed one by one, each in the first nearby spot that doesn't cover another.
  const T = 96, GAP = 44, LABEL = 22;           // picture size, gap from daffodil (doubled 2026-12-12), room for the name
  const placed = [];
  const FLOWER = 16;                            // keep pictures at least this far from every daffodil's centre
  const free = (x, y) => x >= 4 && y >= 4 && x + T <= W - 4 && y + T + LABEL <= H - 4 &&
    placed.every(b => x + T + 6 < b.x || b.x + T + 6 < x || y + T + LABEL + 6 < b.y || b.y + T + LABEL + 6 < y) &&
    marks.every(({ xy: [fx, fy] }) => fx + FLOWER < x || x + T + FLOWER < fx ||
      fy + FLOWER < y || y + T + LABEL + FLOWER < fy);
  // Straight up is tried first, then straight down, then the sides and corners.
  // Each spot keeps a clear gap of at least d between the daffodil and the picture+name block.
  // When the picture sits above its daffodil, the name goes on top so it never covers the flower.
  const DIRS = [[0, -1], [0, 1], [1, -1], [1, 0], [1, 1], [-1, 1], [-1, 0], [-1, -1]];
  function spot(mx, my) {
    for (let ring = 1; ring <= 6; ring++) {
      const d = GAP + (ring - 1) * 60;
      for (const [sx, sy] of DIRS) {
        const x = mx + sx * (d + T / 2) - T / 2, y = my + sy * (d + (T + LABEL) / 2) - (T + LABEL) / 2;
        if (free(x, y)) return { x, y, top: sy < 0 };
      }
    }
    return { x: Math.min(Math.max(4, mx - T / 2), W - T - 4), y: Math.min(Math.max(4, my + GAP), H - T - LABEL - 4), top: false };
  }
  const short = s => (s.length > 14 ? s.slice(0, 13) + "…" : s);

  const ours = el("g", {});
  const marks = data.deep.map(o => ({ o, xy: proj(o.ra, o.dec) }));
  marks.sort((a, b) => a.xy[0] - b.xy[0]);
  marks.forEach(({ o, xy: [x, y] }) => {
    const b = spot(x, y);
    placed.push(b);
    const a = el("a", { href: `/${o.slug}/`, class: "obj", "data-cat": o.cat || "" }, ours);
    a.appendChild(document.createElementNS(NS, "title")).textContent =
      `${o.name}${o.kind ? " · " + o.kind : ""} · ${o.nights} night${o.nights === 1 ? "" : "s"}`;
    // the picture itself (py) sits below its name when the block is above the daffodil
    const px = b.x, py = b.top ? b.y + LABEL : b.y;
    // line from the daffodil to the nearest edge of the picture
    const ex = Math.min(Math.max(x, px), px + T), ey = Math.min(Math.max(y, py), py + T);
    el("line", { x1: x, y1: y, x2: ex, y2: ey, class: "lead" }, a);
    el("rect", { x: px, y: py, width: T, height: T, rx: 3, class: "frame-bg" }, a);
    if (o.img) {
      el("image", { href: o.img, x: px, y: py, width: T, height: T,
        preserveAspectRatio: "xMidYMid slice" }, a);
    } else {
      daffodil(a, px + T / 2, py + T / 2);   // no picture yet: a daffodil in the empty frame
    }
    el("rect", { x: px, y: py, width: T, height: T, rx: 3, class: "frame" }, a);
    el("text", { x: px + T / 2, y: b.top ? b.y + 15 : py + T + 17, class: "label" }, a).textContent = short(o.name);
    el("circle", { cx: x, cy: y, r: 10, fill: "#f5c842", filter: `url(#glow${idx})`, opacity: 0.5 }, a);
    daffodil(a, x, y);
    el("circle", { cx: x, cy: y, r: 14, fill: "transparent" }, a);   // tap target
  });

  if (svg.dataset.overlay && window.CONSTELLATIONS) nameConstellations(svg);
  }

  // Constellation map only: point at (or tap) any spot to see which constellation it is in
  function nameConstellations(svg) {
    const C = window.CONSTELLATIONS, wrap = svg.parentElement;
    const tip = document.createElement("div");
    tip.className = "con-tip";
    tip.hidden = true;
    wrap.appendChild(tip);
    const hide = () => { tip.hidden = true; };
    const show = e => {
      if (e.target.closest(".obj")) return hide();      // pictures and daffodils have their own names
      const r = svg.getBoundingClientRect();
      const mx = e.clientX - r.left, my = e.clientY - r.top;
      const row = C.rows[Math.floor(my / r.height * C.h)];
      if (!row || mx < 0 || mx >= r.width) return hide();
      let i = 0;
      for (let left = Math.floor(mx / r.width * C.w); left >= row[i + 1]; i += 2) left -= row[i + 1];
      const [name, meaning] = C.names[row[i]];
      tip.innerHTML = `<b>${name}</b><span>${meaning}</span>`;
      tip.hidden = false;
      // just above the pointer, or below it near the top edge, and always inside the map
      const w = tip.offsetWidth, h = tip.offsetHeight;
      tip.style.left = Math.min(Math.max(4, mx - w / 2), r.width - w - 4) + "px";
      tip.style.top = (my - h - 14 >= 4 ? my - h - 14 : my + 22) + "px";
    };
    svg.addEventListener("pointermove", e => { if (e.pointerType !== "touch") show(e); });
    svg.addEventListener("pointerleave", e => { if (e.pointerType !== "touch") hide(); });
    svg.addEventListener("click", show);
    document.addEventListener("click", e => { if (!svg.contains(e.target)) hide(); });
  }

  // Legend: hovering a category lights up its daffodils (on every map) and fades out the rest
  document.querySelectorAll(".leg").forEach(leg => {
    const cat = leg.dataset.cat;
    const on = () => maps.forEach(svg => {
      svg.classList.add("filtering");
      svg.querySelectorAll(".obj").forEach(a => a.classList.toggle("hi", a.dataset.cat === cat));
    });
    const off = () => maps.forEach(svg => svg.classList.remove("filtering"));
    leg.addEventListener("mouseenter", on);
    leg.addEventListener("mouseleave", off);
    leg.addEventListener("focus", on);
    leg.addEventListener("blur", off);
  });

})();
