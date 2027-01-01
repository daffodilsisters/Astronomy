// Tap any photo or drawing on an object's page and it fills the screen. Galaxies with a
// data-flight folder (see `flight: true` in objects/*.md) also get a Travel button; the flight's
// code and pictures load only once the photo is opened.
(function () {
  const pics = document.querySelectorAll(".night figure img, .night .side img");
  if (!pics.length) return;
  const calm = matchMedia("(prefers-reduced-motion: reduce)"), wait = ms => new Promise(r => setTimeout(r, ms));
  const box = document.createElement("div");
  box.className = "viewer"; box.hidden = true;
  box.setAttribute("role", "dialog"); box.setAttribute("aria-modal", "true"); box.setAttribute("aria-label", "Picture");
  box.innerHTML = '<img alt=""><button class="viewer-go" type="button">Travel</button><button class="viewer-x" type="button" aria-label="Close">✕</button>';
  document.body.append(box);
  const [big, go, x] = box.children, flights = new Map();
  let now = null, from = null, away = false, trip = 0;

  function script(src) { return new Promise((ok, no) => { const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = no; document.head.append(s); }); }
  let code;
  function prepare(f) {
    return f.load ??= (code ??= script(pics[0].closest(".object").dataset.flightJs))
      .then(() => { f.flight = new Flight(f.cv); return f.flight.load(f.dir); })
      .catch(e => { f.load = null; if (!window.Flight) code = null; throw e; });
  }
  function open(img) {
    from = img; now = null; away = false; trip++;
    const dir = img.dataset.flight;
    big.src = img.dataset.full || img.src; big.alt = img.alt;
    for (const f of flights.values()) f.cv.style.display = "none";
    go.hidden = !dir; go.textContent = "Travel"; go.disabled = false; go.classList.remove("off");
    box.classList.toggle("calm", calm.matches);
    box.hidden = false; document.body.style.overflow = "hidden";
    if (box.requestFullscreen) box.requestFullscreen()
      .then(() => { if (box.hidden && document.fullscreenElement) document.exitFullscreen(); }).catch(() => {});   // closed before it got there
    if (dir) {
      if (!flights.has(dir)) {
        const f = { dir, cv: document.createElement("canvas") };
        f.cv.setAttribute("aria-hidden", "true"); big.after(f.cv); flights.set(dir, f);
        new ResizeObserver(() => { if (now === f && f.flight && f.flight.ready && !box.hidden) f.flight.draw(f.flight.u); }).observe(f.cv);
      }
      now = flights.get(dir); now.cv.style.display = ""; prepare(now).catch(() => {});
    }
    (dir ? go : x).focus({ preventScroll: true });
  }
  function close() {
    if (box.hidden) return;
    trip++; box.hidden = true; document.body.style.overflow = "";
    if (now) { if (now.flight) now.flight.stop(); now.cv.classList.remove("on"); }
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    from.focus({ preventScroll: true });
  }
  async function travel() {
    const me = ++trip, f = now, here = () => me === trip;
    go.disabled = true;
    try { if (!f.flight || !f.flight.ready) { go.textContent = "Getting ready…"; await prepare(f); } }
    catch (e) { if (here()) go.hidden = true; return; }        // too old a browser: the full-screen photo still works
    if (!here()) return;
    go.classList.add("off");
    if (calm.matches) {                                       // no motion: just fade between the two views
      if (away) f.cv.classList.remove("on"); else { f.flight.draw(f.flight.end); f.cv.classList.add("on"); }
      await wait(900);
    } else {
      if (!away) { f.flight.draw(0); f.cv.classList.add("on"); await wait(200); if (!here()) return; }
      await f.flight.fly(away);
      if (here() && away) f.cv.classList.remove("on");
    }
    if (!here()) return;
    away = !away; go.textContent = away ? "Fly home" : "Travel"; go.classList.remove("off"); go.disabled = false;
  }
  for (const img of pics) {
    img.classList.add("can-open"); img.tabIndex = 0; img.setAttribute("role", "button");
    img.addEventListener("click", () => open(img));
    img.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(img); } });
  }
  go.addEventListener("click", travel); x.addEventListener("click", close);
  box.addEventListener("keydown", e => {                      // keep Tab inside the open picture
    if (e.key !== "Tab") return;
    e.preventDefault(); (document.activeElement === x && !go.hidden && !go.disabled ? go : x).focus();
  });
  addEventListener("keydown", e => { if (e.key === "Escape") close(); });
  document.addEventListener("fullscreenchange", () => { if (!document.fullscreenElement) close(); });
})();
