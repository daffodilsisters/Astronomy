// Our Universe: swipe through targets. Works out "good right now" and the Moon from today's date.
(function () {
  const D = window.UNIVERSE, LAT = 44.0, LON = -72.7;   // middle of Vermont
  const rad = Math.PI / 180, deg = 180 / Math.PI;
  const jd = t => t / 86400000 + 2440587.5;
  function sunRaDec(J) {
    const n = J - 2451545, L = 280.46 + 0.9856474 * n, g = (357.528 + 0.9856003 * n) * rad;
    const lam = (L + 1.915 * Math.sin(g) + 0.02 * Math.sin(2 * g)) * rad, eps = 23.439 * rad;
    return [Math.atan2(Math.cos(eps) * Math.sin(lam), Math.cos(lam)) * deg / 15, Math.asin(Math.sin(eps) * Math.sin(lam)) * deg];
  }
  function alt(J, raH, dec) {
    const lst = 280.46061837 + 360.98564736629 * (J - 2451545) + LON;
    const H = (lst - raH * 15) * rad, p = LAT * rad, d = dec * rad;
    return Math.asin(Math.sin(p) * Math.sin(d) + Math.cos(p) * Math.cos(d) * Math.cos(H)) * deg;
  }
  // hours a target is high enough while the sky is dark, on the night that starts on day t
  function hours(o, t) {
    const day = new Date(t); day.setHours(16, 0, 0, 0);
    const top = 90 - Math.abs(LAT - o.dec), min = Math.max(15, Math.min(30, top - 10));
    let n = 0;
    for (let k = 0; k < 96; k++) {   // 16 hours, 10-minute steps
      const J = jd(day.getTime() + k * 600000), s = sunRaDec(J);
      if (alt(J, s[0], s[1]) < -15 && alt(J, o.ra, o.dec) > min) n++;
    }
    return n / 6;
  }
  const now = Date.now(), DAY = 86400000;
  D.targets.forEach(o => {
    const h0 = (hours(o, now) + hours(o, now + 7 * DAY) + hours(o, now + 14 * DAY)) / 3;
    const later = hours(o, now + 45 * DAY);
    o.good = h0 >= 2;
    o.leaving = o.good && (later < 2 || later < 0.6 * h0);
  });

  // the Moon
  const P = 29.530588853, age = ((jd(now) - 2451550.1) % P + P) % P;
  const lit = (1 - Math.cos(2 * Math.PI * age / P)) / 2;
  const nextNew = new Date(now + (P - age) * DAY);
  const fmt = d => d.toLocaleDateString("en-US", { month: "long", day: "numeric" });
  const banner = document.getElementById("moon");
  const icon = ["🌑", "🌒", "🌓", "🌔", "🌕", "🌖", "🌗", "🌘"][Math.round(age / P * 8) % 8];
  if (lit < 0.35) banner.innerHTML = `<b>${icon} Dark sky this week!</b> The Moon is small, so it's a great time for galaxies and dusty targets.`;
  else if (lit > 0.65) banner.innerHTML = `<b>${icon} Bright Moon this week.</b> Pick a target that says "OK with the Moon." The next dark week starts around ${fmt(new Date(nextNew - 3 * DAY))}.`;
  else banner.innerHTML = `<b>${icon} The Moon is ${age < P / 2 ? "growing" : "shrinking"}.</b> ${age < P / 2 ? `Dark-sky targets are best in the early evening, until about ${fmt(new Date(now + (P / 2 - age) * DAY))}.` : "Dark-sky targets get better every night this week."}`;

  // cards
  const blurb = o => { if (!o.more) return o.text; const k = o.text.indexOf("Look for"); return k < 0 ? o.text + " " + o.more : o.text.slice(0, k) + o.more + " " + o.text.slice(k); };
  const picks = new Set(JSON.parse(localStorage.getItem("ou-picks") || "[]"));
  const deck = document.getElementById("deck"), jump = document.getElementById("jump");
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  deck.innerHTML = D.targets.map((o, i) => `
<section class="ou-card" id="${o.slug}" data-i="${i}">
  <div class="ou-pic">
    <img src="${o.img}" alt="${esc(o.name)}" ${i > 2 ? 'loading="lazy"' : ""} onerror="this.outerHTML='<div class=&quot;ou-soon&quot;>✨ Picture coming soon ✨</div>'">
    ${o.got ? `<a class="sticker star" href="${o.link}" title="We got it!"><svg viewBox="0 0 100 100"><defs><radialGradient id="g${i}" cx="40%" cy="35%"><stop offset="0" stop-color="#fff6b0"/><stop offset=".5" stop-color="#ffd21f"/><stop offset="1" stop-color="#d99400"/></radialGradient></defs><path d="M50 4l13 30 32 3-24 21 7 32-28-17-28 17 7-32L5 37l32-3z" fill="url(#g${i})" stroke="#8a5a00" stroke-width="3" stroke-linejoin="round"/></svg><span>We got it!</span></a>` : ""}
    ${o.leaving ? `<span class="sticker uni rainbow"><i>🦄</i><span>Last chance!</span></span>` : o.good ? `<span class="sticker uni"><i>🦄</i><span>Good now</span></span>` : ""}
  </div>
  <div class="ou-text">
    <div class="ou-head">
      <h2><span class="ou-id">${esc(o.ids.join(" & "))}</span> ${esc(o.name)}</h2>
      <button class="heart${picks.has(o.slug) ? " on" : ""}" data-slug="${o.slug}" aria-label="We want this one!">♥</button>
    </div>
    <p class="ou-kind">${esc(o.kind)} in ${esc(o.con)} · <span class="moon-tag ${o.moon}">${o.moon === "dark" ? "🌑 Needs a dark, moonless night" : "🌕 OK with the Moon"}</span></p>
    <p class="ou-blurb">${esc(blurb(o))}</p>
    ${o.got ? `<p class="ou-mine"><a href="${o.link}">⭐ See our picture and drawings →</a></p>` : `<p class="ou-credit">Picture: ${o.credit}</p>`}
  </div>
</section>`).join("");
  deck.addEventListener("click", e => {
    const b = e.target.closest(".heart"); if (!b) return;
    const s = b.dataset.slug; picks.has(s) ? picks.delete(s) : picks.add(s);
    b.classList.toggle("on"); localStorage.setItem("ou-picks", JSON.stringify([...picks])); if (mode === "picks") show();
  });

  // filters + jump bar
  let mode = "all";
  function show() {
    const vis = D.targets.filter(o => mode === "all" || (mode === "good" && o.good) || (mode === "picks" && picks.has(o.slug)));
    const on = new Set(vis.map(o => o.slug));
    deck.querySelectorAll(".ou-card").forEach(c => c.hidden = !on.has(c.id));
    document.getElementById("empty").hidden = vis.length > 0;
    jump.innerHTML = vis.map(o => `<a href="#${o.slug}" data-s="${o.slug}">${esc(o.ids[0].replace("NGC ", "N").replace("IC ", "IC"))}</a>`).join("");
    deck.scrollLeft = 0; mark();
  }
  document.querySelectorAll(".ou-filter button").forEach(b => b.onclick = () => {
    mode = b.dataset.m; document.querySelectorAll(".ou-filter button").forEach(x => x.classList.toggle("on", x === b)); show();
  });
  jump.addEventListener("click", e => {
    const a = e.target.closest("a"); if (!a) return; e.preventDefault();
    document.getElementById(a.dataset.s).scrollIntoView({ behavior: "smooth", inline: "start", block: "nearest" });
  });
  function current() {
    const cards = [...deck.querySelectorAll(".ou-card:not([hidden])")];
    return cards[Math.round(deck.scrollLeft / deck.clientWidth)] || cards[0];
  }
  function mark() {
    const c = current(); if (!c) return;
    jump.querySelectorAll("a").forEach(a => { const on = a.dataset.s === c.id; a.classList.toggle("on", on); if (on) a.scrollIntoView({ block: "nearest", inline: "center" }); });
  }
  let tm; deck.addEventListener("scroll", () => { clearTimeout(tm); tm = setTimeout(mark, 120); });
  document.getElementById("prev").onclick = () => deck.scrollBy({ left: -deck.clientWidth, behavior: "smooth" });
  document.getElementById("next").onclick = () => deck.scrollBy({ left: deck.clientWidth, behavior: "smooth" });
  document.addEventListener("keydown", e => { if (e.key === "ArrowRight") document.getElementById("next").click(); if (e.key === "ArrowLeft") document.getElementById("prev").click(); });
  show();
})();
