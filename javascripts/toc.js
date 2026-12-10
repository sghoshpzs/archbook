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
    if (box && window.matchMedia("(min-width: 1340px)").matches) box.removeAttribute("open");

    var current = -1;
    function update() {
      var idx = 0;
      for (var i = 0; i < heads.length; i++) {
        if (heads[i].getBoundingClientRect().top < 140) idx = i; else break;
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
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
