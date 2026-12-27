// Builds the left sticky TOC and the right "dash rail" from the post's h2/h3 headings,
// and highlights the section currently being read.
(function () {
  function init() {
    if (document.querySelector(".side-toc")) return;
    var content = document.querySelector(".post-content");
    if (!content || !document.querySelector(".post-toc")) return;  // posts only

    var heads = Array.prototype.filter.call(
      content.querySelectorAll("h2[id], h3[id]"),
      function (h) { return !h.closest(".tabbed-content, details, .admonition"); }
    );
    if (heads.length < 3) return;

    var side = document.createElement("nav");
    side.className = "side-toc";
    side.innerHTML = '<div class="side-toc__title">Contents</div>';
    var rail = document.createElement("nav");
    rail.className = "dash-rail";
    rail.setAttribute("aria-label", "Section progress");

    var sideLinks = [], railLinks = [];
    heads.forEach(function (h) {
      var text = h.textContent.replace(/¶$/, "").trim();
      var lvl = h.tagName.toLowerCase();
      var a = document.createElement("a");
      a.href = "#" + h.id; a.textContent = text;
      a.className = lvl + (h.classList.contains("part") ? " part" : "");
      side.appendChild(a); sideLinks.push(a);
      var d = document.createElement("a");
      d.href = "#" + h.id; d.className = lvl; d.setAttribute("data-title", text);
      d.setAttribute("aria-label", text);
      rail.appendChild(d); railLinks.push(d);
    });
    document.body.appendChild(side);
    document.body.appendChild(rail);

    // Wide screens show the left TOC, so collapse the top box there.
    var box = document.querySelector(".post-toc");
    if (box && window.matchMedia("(min-width: 1400px)").matches) box.removeAttribute("open");

    // Phones and tablets: a floating button opens the same contents list as a sheet.
    var root = document.documentElement;
    var fab = document.createElement("button");
    fab.type = "button"; fab.className = "toc-fab";
    fab.setAttribute("aria-expanded", "false");
    fab.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 5h2v2H3zm4 0h14v2H7zM3 11h2v2H3zm4 0h14v2H7zM3 17h2v2H3zm4 0h14v2H7z"/></svg>Contents';
    var backdrop = document.createElement("div");
    backdrop.className = "toc-backdrop";
    side.setAttribute("aria-label", "Contents");
    function sheet(open) {
      root.classList.toggle("toc-open", open);
      fab.setAttribute("aria-expanded", String(open));
      var act = side.querySelector("a.active");
      if (open && act) { side.scrollTop = act.offsetTop - side.clientHeight / 2; act.focus({ preventScroll: true }); }
    }
    fab.addEventListener("click", function () { sheet(true); });
    backdrop.addEventListener("click", function () { sheet(false); });
    side.addEventListener("click", function (e) { if (e.target.closest("a")) sheet(false); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && root.classList.contains("toc-open")) { sheet(false); fab.focus(); }
    });
    document.body.appendChild(backdrop);
    document.body.appendChild(fab);

    var current = -1;
    function update() {
      fab.classList.toggle("is-shown", heads[0].getBoundingClientRect().top < 60);
      var idx = 0;
      for (var i = 0; i < heads.length; i++) {
        if (heads[i].getBoundingClientRect().top < 212) idx = i; else break;
      }
      if (idx === current) return;
      current = idx;
      sideLinks.forEach(function (l, i) { l.classList.toggle("active", i === idx); });
      railLinks.forEach(function (l, i) { l.classList.toggle("active", i === idx); });
      var act = sideLinks[idx];
      if (act && (act.offsetTop < side.scrollTop || act.offsetTop > side.scrollTop + side.clientHeight - 30)) {
        side.scrollTop = act.offsetTop - side.clientHeight / 2;
      }
    }
    window.addEventListener("scroll", update, { passive: true });
    update();
  }
  // Marks tables that have more to scroll to on the right (faded edge in extra.css).
  function initTables() {
    var wraps = document.querySelectorAll(".md-typeset__scrollwrap");
    function mark(w) { w.classList.toggle("more-right", w.scrollWidth - w.clientWidth - w.scrollLeft > 4); }
    var ro = window.ResizeObserver && new ResizeObserver(function (es) { es.forEach(function (e) { mark(e.target); }); });
    wraps.forEach(function (w) {
      w.addEventListener("scroll", function () { mark(w); }, { passive: true });
      if (ro) ro.observe(w); else mark(w);
    });
  }
  function start() { init(); initTables(); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
