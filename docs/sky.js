// Daffodil Sisters sky: the whole sky as one Milky Way panorama (NASA/Gaia,
// galactic coordinates), with a daffodil at the real spot of everything we've found.
(function () {
  const svg = document.getElementById("sky");
  const tip = document.getElementById("tip");
  const data = window.SKY_DATA || { deep: [], solar: [] };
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
  defs.innerHTML = `<filter id="glow" x="-200%" y="-200%" width="500%" height="500%">
    <feGaussianBlur stdDeviation="6"/></filter>`;
  el("image", { href: "/milkyway.jpg", x: 0, y: 0, width: W, height: H, preserveAspectRatio: "none" });

  // A little daffodil: six pale petals around a ruffled golden trumpet
  function daffodil(parent, x, y) {
    const g = el("g", { transform: `translate(${x},${y}) scale(1.6)` }, parent);
    const f = el("g", { class: "daff" }, g);
    for (let i = 0; i < 6; i++) {
      el("ellipse", { cx: 0, cy: -7, rx: 3.6, ry: 7, fill: "#fbe9a0",
        stroke: "#e9c94f", "stroke-width": 0.6, transform: `rotate(${i * 60})` }, f);
    }
    el("circle", { r: 4.6, fill: "#f2a91d", stroke: "#c9780c", "stroke-width": 0.9,
      "stroke-dasharray": "1.6 1" }, f);
    el("circle", { r: 1.8, fill: "#d9840f" }, f);
  }

  const ours = el("g", {});
  data.deep.forEach(o => {
    const [x, y] = proj(o.ra, o.dec);
    const a = el("a", { href: `/${o.slug}/`, class: "obj" }, ours);
    el("circle", { cx: x, cy: y, r: 26, fill: "#f5c842", filter: "url(#glow)", opacity: 0.5 }, a);
    daffodil(a, x, y);
    el("circle", { cx: x, cy: y, r: 34, fill: "transparent" }, a);   // big tap target
    a.addEventListener("mouseenter", () => show(o, a));
    a.addEventListener("mouseleave", () => (tip.hidden = true));
  });

  function show(o, a) {
    const box = a.getBoundingClientRect(), wrap = svg.parentNode.getBoundingClientRect();
    tip.innerHTML = `${o.img ? `<img src="${o.img}" alt="">` : ""}
      <strong>${o.name}</strong><span>${o.kind}${o.kind ? " · " : ""}${o.nights} night${o.nights === 1 ? "" : "s"}</span>`;
    tip.hidden = false;
    const left = Math.min(box.left - wrap.left + 30, wrap.width - tip.offsetWidth - 8);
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
