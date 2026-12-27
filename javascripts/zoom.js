// Adds an "enlarge" button to every mermaid diagram and every figure image.
// Enlarged view: full-screen overlay with zoom in / zoom out / close (Esc closes).
(function () {
  var LEVELS = [0.5, 0.75, 1, 1.25, 1.5, 2, 2.5, 3];

  function btn(label, title, cls) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = "zoomable__btn " + (cls || "");
    b.title = title;
    b.setAttribute("aria-label", title);
    b.innerHTML = label;
    return b;
  }

  function wrap(target) {
    if (target.closest(".zoomable")) return;
    var box = document.createElement("div");
    box.className = "zoomable";
    var body = document.createElement("div");
    body.className = "zoomable__body";
    var bar = document.createElement("div");
    bar.className = "zoomable__bar";
    var out = btn("&minus;", "Zoom out", "zoomable__zoom");
    var inn = btn("+", "Zoom in", "zoomable__zoom");
    var toggle = btn("&#x2922;", "Enlarge diagram", "zoomable__toggle");
    bar.appendChild(out); bar.appendChild(inn); bar.appendChild(toggle);
    target.parentNode.insertBefore(box, target);
    body.appendChild(target);
    box.appendChild(bar); box.appendChild(body);

    var level = 2; // index of 1.0
    // CSS zoom alone would let a width:100% diagram shrink back to the window, so pin the
    // body to the width it had at 100 % and zoom that.
    var base = 0;
    function apply() {
      var on = box.classList.contains("is-zoomed");
      body.style.zoom = on ? LEVELS[level] : "";
      body.style.width = on && base ? base + "px" : "";
    }
    function close() {
      box.classList.remove("is-zoomed");
      document.documentElement.classList.remove("zoomable-open");
      toggle.innerHTML = "&#x2922;"; toggle.title = "Enlarge diagram"; level = 2; base = 0; apply();
    }
    toggle.addEventListener("click", function () {
      if (box.classList.contains("is-zoomed")) return close();
      box.classList.add("is-zoomed");
      document.documentElement.classList.add("zoomable-open");
      toggle.innerHTML = "&#x2715;"; toggle.title = "Close (Esc)";
      body.style.width = ""; base = body.getBoundingClientRect().width;
      // Phones: figures open at their own size; start very wide ones smaller, then drag to look around
      var img = body.querySelector("img");
      while (img && base < 600 && level > 0 && img.naturalWidth * LEVELS[level] > 900) level--;
      apply();
      box.scrollTop = box.scrollLeft = 0;
    });
    body.addEventListener("click", function (e) {
      if (window.matchMedia("(pointer: coarse)").matches && !box.classList.contains("is-zoomed") && !e.target.closest("a")) toggle.click();
    });
    inn.addEventListener("click", function () { if (level < LEVELS.length - 1) level++; apply(); });
    out.addEventListener("click", function () { if (level > 0) level--; apply(); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && box.classList.contains("is-zoomed")) close();
    });
  }

  // Material renders mermaid asynchronously, replacing <pre class="mermaid"> with a
  // <div class="mermaid"> shadow host, so watch for those hosts as they appear.
  function scan() {
    document.querySelectorAll(".md-typeset div.mermaid, .md-typeset figure img").forEach(wrap);
  }
  function init() {
    scan();
    var root = document.querySelector(".md-typeset") || document.body;
    new MutationObserver(function (muts) {
      for (var i = 0; i < muts.length; i++) {
        for (var j = 0; j < muts[i].addedNodes.length; j++) {
          var n = muts[i].addedNodes[j];
          if (n.nodeType === 1 && n.matches("div.mermaid")) wrap(n);
        }
      }
    }).observe(root, { childList: true, subtree: true });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
