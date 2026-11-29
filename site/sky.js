// Daffodil Sisters sky chart: the sky as seen looking up from Vermont,
// with the North Star in the middle. Everything is drawn from real coordinates.
(function () {
  const svg = document.getElementById("sky");
  const tip = document.getElementById("tip");
  const data = window.SKY_DATA || { deep: [], solar: [] };
  const NS = "http://www.w3.org/2000/svg";
  const C = 500, R = 470, DEC_MIN = -35;
  const rad = Math.PI / 180;

  // RA in hours, Dec in degrees -> x, y. Facing north and looking up, RA runs
  // clockwise; 0h at the top puts Cassiopeia overhead like a December evening.
  function proj(ra, dec) {
    const r = ((90 - dec) / (90 - DEC_MIN)) * R;
    const t = ra * 15 * rad;
    return [C + r * Math.sin(t), C - r * Math.cos(t)];
  }
  function el(name, attrs, parent) {
    const e = document.createElementNS(NS, name);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    (parent || svg).appendChild(e);
    return e;
  }

  // Glow filters and clipping
  const defs = el("defs", {});
  defs.innerHTML = `
    <radialGradient id="bg" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#16264a"/><stop offset="100%" stop-color="#070d1a"/>
    </radialGradient>
    <filter id="mw" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="22"/></filter>
    <filter id="glow" x="-200%" y="-200%" width="500%" height="500%"><feGaussianBlur stdDeviation="6"/></filter>
    <clipPath id="disc"><circle cx="${C}" cy="${C}" r="${R}"/></clipPath>`;

  el("circle", { cx: C, cy: C, r: R, fill: "url(#bg)", stroke: "#24345a" });
  const sky = el("g", { "clip-path": "url(#disc)" });

  // Milky Way: the galactic plane converted to sky coordinates
  const aG = 192.85948 * rad, dG = 27.12825 * rad, lN = 122.93192 * rad;
  function gal2eq(l, b) {
    l *= rad; b *= rad;
    const sd = Math.sin(b) * Math.sin(dG) + Math.cos(b) * Math.cos(dG) * Math.cos(lN - l);
    const a = aG + Math.atan2(Math.cos(b) * Math.sin(lN - l),
      Math.cos(dG) * Math.sin(b) - Math.sin(dG) * Math.cos(b) * Math.cos(lN - l));
    return [((a / rad / 15) + 24) % 24, Math.asin(sd) / rad];
  }
  let seg = [];
  const segs = [];
  for (let l = 0; l <= 360; l += 2) {
    const [ra, dec] = gal2eq(l, 0);
    if (dec > DEC_MIN - 10) seg.push(proj(ra, dec));
    else if (seg.length) { segs.push(seg); seg = []; }
  }
  if (seg.length) segs.push(seg);
  const mw = el("g", { filter: "url(#mw)", opacity: 0.55 }, sky);
  segs.forEach(s => el("polyline", {
    points: s.map(p => p.join(",")).join(" "), fill: "none",
    stroke: "#8fa3d6", "stroke-width": 70, "stroke-linecap": "round", "stroke-linejoin": "round"
  }, mw));

  // Grid: declination rings and hour spokes
  const grid = el("g", { stroke: "#2a3c66", "stroke-width": 1, fill: "none", opacity: 0.6 }, sky);
  [60, 30, 0, -30].forEach(d => el("circle", { cx: C, cy: C, r: ((90 - d) / (90 - DEC_MIN)) * R }, grid));
  for (let h = 0; h < 24; h += 2) {
    const [x, y] = proj(h, DEC_MIN);
    el("line", { x1: C, y1: C, x2: x, y2: y }, grid);
  }

  // Faint background stars (fixed seed so they never move between visits)
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const faint = el("g", { fill: "#dfe6ff" }, sky);
  for (let i = 0; i < 900; i++) {
    const ra = rnd() * 24, dec = Math.asin(rnd() * 2 - 1) / rad;
    if (dec < DEC_MIN) continue;
    const [x, y] = proj(ra, dec);
    el("circle", { cx: x, cy: y, r: (rnd() ** 3) * 1.6 + 0.3, opacity: 0.25 + rnd() * 0.5 }, faint);
  }

  // Bright stars and three shapes kids can find
  const S = {
    Polaris: [2.53, 89.26], Vega: [18.62, 38.78], Deneb: [20.69, 45.28], Altair: [19.85, 8.87],
    Capella: [5.28, 46.0], Arcturus: [14.26, 19.18], Betelgeuse: [5.92, 7.41], Rigel: [5.24, -8.2],
    Sirius: [6.75, -16.72], Aldebaran: [4.6, 16.51], Procyon: [7.66, 5.22], Pollux: [7.76, 28.03],
    Castor: [7.58, 31.89], Regulus: [10.14, 11.97], Spica: [13.42, -11.16], Antares: [16.49, -26.43],
    Fomalhaut: [22.96, -29.62],
    Dubhe: [11.06, 61.75], Merak: [11.03, 56.38], Phecda: [11.9, 53.69], Megrez: [12.26, 57.03],
    Alioth: [12.9, 55.96], Mizar: [13.4, 54.93], Alkaid: [13.79, 49.31],
    Caph: [0.15, 59.15], Schedar: [0.68, 56.54], GamCas: [0.95, 60.72], Ruchbah: [1.43, 60.24], Segin: [1.91, 63.67],
    Bellatrix: [5.42, 6.35], Mintaka: [5.53, -0.3], Alnilam: [5.6, -1.2], Alnitak: [5.68, -1.94], Saiph: [5.8, -9.67],
  };
  const shapes = {
    "Big Dipper": ["Dubhe", "Merak", "Phecda", "Megrez", "Alioth", "Mizar", "Alkaid"],
    "Cassiopeia": ["Caph", "Schedar", "GamCas", "Ruchbah", "Segin"],
    "Orion": ["Betelgeuse", "Alnitak", "Alnilam", "Mintaka", "Bellatrix", "Betelgeuse", "", "Bellatrix", "Mintaka", "Rigel", "", "Alnitak", "Saiph"],
  };
  const lines = el("g", { stroke: "#5b74a8", "stroke-width": 1.2, fill: "none", opacity: 0.7 }, sky);
  const labels = el("g", { fill: "#7f93bd", "font-size": 15, "font-family": "system-ui, sans-serif" }, sky);
  for (const name in shapes) {
    let pts = [];
    const flush = () => { if (pts.length > 1) el("polyline", { points: pts.join(" ") }, lines); pts = []; };
    shapes[name].forEach(s => s ? pts.push(proj(...S[s]).join(",")) : flush());
    flush();
    const first = proj(...S[shapes[name][0]]);
    const t = el("text", { x: first[0] + 10, y: first[1] - 12, "font-style": "italic" }, labels);
    t.textContent = name;
  }
  const bright = el("g", { fill: "#fff7e0" }, sky);
  const named = ["Polaris", "Vega", "Deneb", "Altair", "Capella", "Arcturus", "Sirius", "Aldebaran", "Regulus", "Spica", "Antares"];
  for (const s in S) {
    const [x, y] = proj(...S[s]);
    el("circle", { cx: x, cy: y, r: named.includes(s) ? 3 : 2.2 }, bright);
    if (named.includes(s)) {
      const right = x > C + 150;   // flip labels near the right edge so they stay inside
      const t = el("text", { x: right ? x - 7 : x + 7, y: y + 4, "font-size": 13,
        "text-anchor": right ? "end" : "start" }, labels);
      t.textContent = s;
    }
  }

  // Our objects: glowing daffodil dots
  const ours = el("g", {}, svg);
  data.deep.forEach(o => {
    const [x, y] = proj(o.ra, o.dec);
    const a = el("a", { href: `/${o.slug}/`, class: "obj" }, ours);
    el("circle", { cx: x, cy: y, r: 18, fill: "#f5c842", filter: "url(#glow)", opacity: 0.55 }, a);
    daffodil(a, x, y);
    el("circle", { cx: x, cy: y, r: 22, fill: "transparent" }, a);   // big tap target
    a.addEventListener("mouseenter", () => show(o, a));
    a.addEventListener("mouseleave", () => (tip.hidden = true));
  });

  // A little daffodil: six pale petals around a ruffled golden trumpet
  function daffodil(parent, x, y) {
    const g = el("g", { transform: `translate(${x},${y})` }, parent);
    const f = el("g", { class: "daff" }, g);
    for (let i = 0; i < 6; i++) {
      el("ellipse", { cx: 0, cy: -7, rx: 3.6, ry: 7, fill: "#fbe9a0",
        stroke: "#e9c94f", "stroke-width": 0.6, transform: `rotate(${i * 60})` }, f);
    }
    el("circle", { r: 4.6, fill: "#f2a91d", stroke: "#c9780c", "stroke-width": 0.9,
      "stroke-dasharray": "1.6 1" }, f);
    el("circle", { r: 1.8, fill: "#d9840f" }, f);
  }

  function show(o, a) {
    const box = a.getBoundingClientRect(), wrap = svg.parentNode.getBoundingClientRect();
    tip.innerHTML = `${o.img ? `<img src="${o.img}" alt="">` : ""}
      <strong>${o.name}</strong><span>${o.kind}${o.kind ? " · " : ""}${o.nights} night${o.nights === 1 ? "" : "s"}</span>`;
    tip.hidden = false;
    const left = Math.min(box.left - wrap.left + 24, wrap.width - tip.offsetWidth - 8);
    tip.style.left = Math.max(8, left) + "px";
    tip.style.top = Math.max(8, box.top - wrap.top - tip.offsetHeight / 2) + "px";
  }

  // The Moon and planets: pictures in the lower-right corner, not plotted
  const solar = document.getElementById("solar");
  data.solar.forEach(o => {
    const a = document.createElement("a");
    a.href = `/${o.slug}/`;
    a.innerHTML = `<img src="${o.img}" alt="${o.name}"><span>${o.name}</span>`;
    solar.appendChild(a);
  });
})();
