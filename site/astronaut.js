// Astronaut background (home page). She fills the screen width and is much taller than the
// screen, so only part of her shows at a time. She scrolls slower than the page, set so the top
// of the page shows her helmet and the bottom of the page shows her boots.
(function () {
  const img = document.querySelector(".astro-bg img");
  if (!img) return;
  let ticking = false;
  function place() {
    ticking = false;
    const view = window.innerHeight;
    const page = Math.max(1, document.documentElement.scrollHeight - view);  // how far the page scrolls
    let travel = Math.max(0, img.offsetHeight - view);                       // how far she moves in total
    if (img.dataset.slow) travel = Math.min(travel, page * 0.6);             // subpages: always slower than the page
    const f = Math.min(1, Math.max(0, window.scrollY / page));
    img.style.transform = `translate3d(0, ${-travel * f}px, 0)`;
  }
  const ask = () => { if (!ticking) { ticking = true; requestAnimationFrame(place); } };
  window.addEventListener("scroll", ask, { passive: true });
  window.addEventListener("resize", ask);
  img.addEventListener("load", ask);
  if (window.ResizeObserver) new ResizeObserver(ask).observe(document.body);  // page grows as the maps load
  ask();
})();
