/* Clap, comment, share and PDF buttons on the post meta line, and the comments widget (overrides/main.html).
   Settings: `extra` in mkdocs.yml. Setup: "Comments and claps" in README.md. */
(function () {
  var MAX_CLAPS = 10;   // per reader per post; the clap worker enforces the same limit
  var IS_PREVIEW = /^(localhost|127\.0\.0\.1)$/.test(location.hostname);

  function toast(box, text) {
    var t = box.querySelector(".post-action__toast");
    if (!t) return;
    t.textContent = text;
    t.classList.add("is-shown");
    clearTimeout(t._timer);
    t._timer = setTimeout(function () { t.classList.remove("is-shown"); }, 1800);
  }

  /* The total comes from the clap worker. The reader's own number stays in this browser,
     only to enforce the limit. Local preview shows totals but never sends claps. */
  function setupClaps(box) {
    var api = (box.dataset.clapsApi || "").replace(/\/+$/, "");
    var path = box.dataset.path;
    var key = "archbook:myclaps:" + path;
    var clap = box.querySelector('[data-action="clap"]');
    var count = clap.querySelector(".post-action__count");
    var mine = 0, total = null, pending = 0, timer;
    try { mine = parseInt(localStorage.getItem(key), 10) || 0; } catch (e) {}

    function show() {
      // `pending` claps are not in the total yet; without a worker, show the reader's own
      var n = total === null ? mine : total + pending;
      count.textContent = n > 0 ? n : "";
      clap.classList.toggle("is-clapped", mine > 0);
    }
    function received(d) {
      if (d && typeof d.claps === "number") total = d.claps;
      show();
    }
    function send() {
      if (!pending || !api || IS_PREVIEW) return;
      var add = pending;
      fetch(api + "/claps", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path: path, add: add }), keepalive: true
      }).then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) { if (d) { pending -= add; received(d); } })
        .catch(function () {});   // offline: the claps go out with the next click
    }

    show();
    if (api) {
      fetch(api + "/claps?path=" + encodeURIComponent(path))
        .then(function (r) { return r.ok ? r.json() : null; }).then(received).catch(function () {});
    }
    clap.addEventListener("click", function () {
      if (mine >= MAX_CLAPS) { toast(box, "Thanks! That's the maximum"); return; }
      mine += 1; pending += 1;
      try { localStorage.setItem(key, mine); } catch (e) {}
      show();
      clap.classList.add("is-pop");
      setTimeout(function () { clap.classList.remove("is-pop"); }, 150);
      clearTimeout(timer);
      timer = setTimeout(send, 900);   // one request per burst of clicks
    });
  }

  /* giscus: GitHub Discussions in an iframe. It also reports the comment count for the top icon,
     so it loads in the background once the page itself is done. */
  function setupComments(box) {
    var holder = document.querySelector(".post-comments .giscus");
    var icon = box.querySelector(".post-action--comments");
    if (!holder || !icon) return;
    var ORIGIN = "https://giscus.app";

    function theme() { return document.body.getAttribute("data-md-color-scheme") === "slate" ? "dark" : "light"; }
    function syncTheme() {
      var f = document.querySelector("iframe.giscus-frame");
      if (f && f.contentWindow) f.contentWindow.postMessage({ giscus: { setConfig: { theme: theme() } } }, ORIGIN);
    }
    window.addEventListener("message", function (e) {
      var d = e.origin === ORIGIN && e.data && e.data.giscus;
      if (!d || !d.discussion) return;
      var n = (d.discussion.totalCommentCount || 0) + (d.discussion.totalReplyCount || 0);
      icon.querySelector(".post-action__count").textContent = n > 0 ? n : "";
      var label = n > 0 ? n + (n === 1 ? " comment" : " comments") : "Go to comments";
      icon.title = label;
      icon.setAttribute("aria-label", label);
    });

    function load() {
      var s = document.createElement("script");
      var data = {
        reactionsEnabled: "0", emitMetadata: "1", inputPosition: "top", strict: "1",
        lang: "en", loading: "eager", theme: theme()
      };
      Object.keys(data).forEach(function (k) { s.dataset[k] = data[k]; });
      Object.keys(holder.dataset).forEach(function (k) { s.dataset[k] = holder.dataset[k]; });
      s.src = ORIGIN + "/client.js";
      s.async = true;
      s.crossOrigin = "anonymous";
      document.body.appendChild(s);
      new MutationObserver(syncTheme)
        .observe(document.body, { attributes: true, attributeFilter: ["data-md-color-scheme"] });
    }
    if (document.readyState === "complete") load();
    else window.addEventListener("load", load);
  }

  function setup() {
    var box = document.querySelector(".post-actions");
    if (!box || box.dataset.ready) return;
    box.dataset.ready = "1";

    setupClaps(box);
    setupComments(box);

    box.querySelector('[data-action="share"]').addEventListener("click", function () {
      var title = (document.querySelector(".post-title") || {}).textContent || document.title;
      var url = location.href.split("#")[0];
      if (navigator.share) {
        navigator.share({ title: title.trim(), url: url }).catch(function () {});
      } else if (navigator.clipboard) {
        navigator.clipboard.writeText(url).then(
          function () { toast(box, "Link copied"); },
          function () { window.prompt("Copy this link:", url); });
      } else {
        window.prompt("Copy this link:", url);
      }
    });

    box.querySelector('[data-action="pdf"]').addEventListener("click", printPost);
  }

  /* PDF / print. Styles are in the "PDF / print" section of extra.css. */
  var PRINT_W = 688;       // px: A4 width minus the side margins (182mm)
  var PRINT_MAX_H = 718;   // px: tallest diagram, 190mm, so it always fits on one page
  var undo = [];

  function restore() {
    while (undo.length) undo.pop()();
  }

  /* Runs for the PDF button and for Ctrl+P; everything is put back afterwards. */
  function prepare() {
    restore();
    var body = document.body, scheme = body.getAttribute("data-md-color-scheme");
    if (scheme && scheme !== "default") {
      body.setAttribute("data-md-color-scheme", "default");
      undo.push(function () { body.setAttribute("data-md-color-scheme", scheme); });
    }
    document.querySelectorAll(".md-typeset details:not([open])").forEach(function (d) {
      d.setAttribute("open", "");
      undo.push(function () { d.removeAttribute("open"); });
    });
    // Mermaid draws inside a closed shadow root, so CSS can't cap its height: measure and scale it.
    document.querySelectorAll(".md-typeset div.mermaid").forEach(function (m) {
      var old = m.getAttribute("style");
      m.style.boxSizing = "border-box";
      m.style.width = PRINT_W + "px";
      var scale = Math.min(1, PRINT_MAX_H / m.offsetHeight);
      m.style.width = "";
      if (scale < 1) {
        m.style.zoom = scale;
        // keep the panel full width but the drawing at the size just measured
        m.style.paddingInline = Math.max(16, (PRINT_W / scale - PRINT_W) / 2 + 16) + "px";
      }
      undo.push(function () {
        if (old === null) m.removeAttribute("style"); else m.setAttribute("style", old);
      });
    });
  }
  window.addEventListener("beforeprint", prepare);
  window.addEventListener("afterprint", restore);

  /* Video thumbnails load lazily; fetch them first (3 s at most) so the PDF isn't missing any. */
  function printPost() {
    var waits = Array.prototype.map.call(document.querySelectorAll(".md-typeset img"), function (img) {
      img.loading = "eager";
      return img.complete ? null : new Promise(function (done) { img.onload = img.onerror = done; });
    });
    var limit = new Promise(function (done) { setTimeout(done, 3000); });
    Promise.race([Promise.all(waits), limit]).then(function () { window.print(); });
  }

  if (window.document$ && window.document$.subscribe) window.document$.subscribe(setup);
  else document.addEventListener("DOMContentLoaded", setup);
})();
