// Lays out consecutive YouTube video cards as one horizontal row,
// with left/right arrows when the row is wider than the column.
(function () {
  function isCardPara(el) {
    return el && el.tagName === "P" && el.children.length === 1 &&
      el.firstElementChild.classList.contains("video-card") &&
      el.textContent.trim() === el.firstElementChild.textContent.trim();
  }

  function build(cards, before) {
    var row = document.createElement("div");
    row.className = "video-row";
    var track = document.createElement("div");
    track.className = "video-row__track";
    cards.forEach(function (c) { track.appendChild(c); });

    function arrow(dir) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "video-row__arrow video-row__arrow--" + dir;
      b.setAttribute("aria-label", dir === "prev" ? "Previous videos" : "Next videos");
      b.innerHTML = dir === "prev" ? "&#8249;" : "&#8250;";
      b.addEventListener("click", function () {
        var step = track.clientWidth * 0.85;
        track.scrollBy({ left: dir === "prev" ? -step : step, behavior: "smooth" });
      });
      return b;
    }
    var prev = arrow("prev"), next = arrow("next");
    row.appendChild(prev); row.appendChild(track); row.appendChild(next);
    before.parentNode.insertBefore(row, before);

    function update() {
      var max = track.scrollWidth - track.clientWidth;
      row.classList.toggle("video-row--scrolls", max > 2);
      prev.disabled = track.scrollLeft <= 2;
      next.disabled = track.scrollLeft >= max - 2;
    }
    track.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    update();
  }

  function init() {
    var content = document.querySelector(".md-content");
    if (!content) return;
    var paras = Array.prototype.filter.call(content.querySelectorAll("p"), isCardPara);
    var done = [];
    paras.forEach(function (p) {
      if (done.indexOf(p) !== -1) return;
      var run = [p], n = p.nextElementSibling;
      while (isCardPara(n)) { run.push(n); n = n.nextElementSibling; }
      done = done.concat(run);
      var cards = run.map(function (q) { return q.firstElementChild; });
      build(cards, p);
      run.forEach(function (q) { q.remove(); });
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
