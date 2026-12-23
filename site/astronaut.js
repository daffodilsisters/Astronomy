// Alyssa backgrounds. She sits behind the page in a fixed layer and drifts up more slowly than
// the page scrolls.
//  - Home page (tall astronaut): her scroll spans the whole page, so the top of the page shows her
//    helmet and the bottom of the page shows her boots.
//  - Object pages (square pictures, data-slow): the page has a clear gap (.bg-window) between
//    "What we learned" and the capture card. She is timed so that when that gap is on screen,
//    all of her shows inside it (data-focus = where her middle is in the picture).
(function () {
  const img = document.querySelector(".astro-bg img");
  if (!img) return;
  const win = document.querySelector(".bg-window");
  const SLOW = 0.3;                 // she moves at 30% of the page's speed
  let ticking = false, pad = 0;
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const pad_el = document.querySelector("main") || document.body;

  // Where she lines up with the gap: her picture top (lined) and the scroll position (sLined).
  function lineUp(view, H) {
    const focus = parseFloat(img.dataset.focus || "0.5") * H;
    const gapMid = win.getBoundingClientRect().top + window.scrollY + win.offsetHeight / 2;
    const lined = clamp(view / 2 - focus, view - H, 0);  // centred on screen if the picture allows it
    return { lined, sLined: gapMid - (lined + focus) };
  }
  // On tall narrow screens the gap may need to rise higher than the page can scroll; if so,
  // add just enough room under the page for that.
  function layout() {
    if (!win) return;
    const view = window.innerHeight, H = img.offsetHeight;
    const maxScroll = document.documentElement.scrollHeight - pad - view;
    const need = Math.max(0, Math.ceil(lineUp(view, H).sLined - maxScroll));
    if (Math.abs(need - pad) > 2) { pad = need; pad_el.style.paddingBottom = need ? `calc(60px + ${need}px)` : ""; }
  }

  function place() {
    ticking = false;
    const view = window.innerHeight, H = img.offsetHeight;
    const page = Math.max(1, document.documentElement.scrollHeight - view);
    const s = window.scrollY;
    let top;
    if (win) {
      const { lined, sLined } = lineUp(view, H);
      top = clamp(lined - SLOW * (s - sLined), view - H, 0);
    } else {
      let travel = Math.max(0, H - view);
      if (img.dataset.slow) travel = Math.min(travel, page * 0.6);
      top = -travel * clamp(s / page, 0, 1);
    }
    img.style.transform = `translate3d(0, ${top}px, 0)`;
  }
  const ask = () => { if (!ticking) { ticking = true; requestAnimationFrame(place); } };
  window.addEventListener("scroll", ask, { passive: true });
  const relayout = () => { layout(); ask(); };
  window.addEventListener("resize", relayout);
  img.addEventListener("load", relayout);
  window.addEventListener("load", relayout);
  if (window.ResizeObserver) new ResizeObserver(ask).observe(document.body);  // page grows as pictures load
  relayout();
})();
