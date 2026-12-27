window.MathJax = {
  tex: {
    inlineMath: [["\\(", "\\)"]],
    displayMath: [["\\[", "\\]"]],
    processEscapes: true,
    processEnvironments: true
  },
  options: {
    ignoreHtmlClass: ".*|",
    processHtmlClass: "arithmatex"
  },
  // MathJax typesets the page once by itself; then long formulas are made to fit small screens.
  startup: {
    pageReady: function () {
      return MathJax.startup.defaultPageReady().then(function () { fitInlineMath(document); });
    }
  }
};

// Inline formulas can't wrap. One wider than its line would make the whole page scroll sideways,
// so it gets its own scroll area (.wide-math in extra.css).
function fitInlineMath(root) {
  var todo = [];
  root.querySelectorAll("span.arithmatex").forEach(function (s) {
    if (s.closest(".md-typeset__scrollwrap")) return;  // tables already scroll
    var line = s.parentElement;
    while (line && getComputedStyle(line).display === "inline") line = line.parentElement;
    var math = s.querySelector("mjx-container");
    if (!line || !math || !line.clientWidth) return;   // inside a closed box: measured when it opens
    var css = getComputedStyle(line);
    var room = line.clientWidth - parseFloat(css.paddingLeft) - parseFloat(css.paddingRight);
    todo.push([s, math.scrollWidth > room + 1 || math.getBoundingClientRect().width > room + 1]);
  });
  todo.forEach(function (x) { x[0].classList.toggle("wide-math", x[1]); });
}
document.addEventListener("toggle", function (e) { if (e.target.open) fitInlineMath(e.target); }, true);
document.addEventListener("change", function (e) { if (e.target.closest(".tabbed-set")) fitInlineMath(e.target.closest(".tabbed-set")); });
(function () {
  var timer;
  window.addEventListener("resize", function () {
    clearTimeout(timer);
    timer = setTimeout(function () { fitInlineMath(document); }, 200);
  });
})();
