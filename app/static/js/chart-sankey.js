/* Lightweight Sankey-like chart for citizen dashboard (no React dependency). */
(function () {
  "use strict";

  function fmt(n) { return (Number(n) || 0).toLocaleString(); }

  function el(tag, attrs, children) {
    var ns = "http://www.w3.org/2000/svg";
    var svgTags = /^(svg|g|path|rect|text|title|defs|linearGradient|stop)$/;
    var node = svgTags.test(tag) ? document.createElementNS(ns, tag) : document.createElement(tag);
    attrs = attrs || {};
    Object.keys(attrs).forEach(function (k) {
      var v = attrs[k];
      if (v === null || v === undefined || v === false) return;
      if (k === "className") node.setAttribute("class", v);
      else if (k === "text") node.textContent = v;
      else node.setAttribute(k, v);
    });
    (children || []).forEach(function (ch) { if (ch) node.appendChild(ch); });
    return node;
  }

  function linkPath(x0, y0, x1, y1, h0, h1) {
    var c = (x1 - x0) * 0.5;
    return [
      "M", x0, y0,
      "C", x0 + c, y0, x1 - c, y1, x1, y1,
      "L", x1, y1 + h1,
      "C", x1 - c, y1 + h1, x0 + c, y0 + h0, x0, y0 + h0,
      "Z"
    ].join(" ");
  }

  function init(root) {
    var raw = root.getAttribute("data-sankey-chart");
    if (!raw) return;
    var cfg;
    try { cfg = JSON.parse(raw); } catch (e) { return; }
    var sig = raw + "|" + (root.clientWidth || 0);
    if (root.__cdzSankeySig === sig && root.querySelector("svg")) return;
    root.__cdzSankeySig = sig;
    var data = Array.isArray(cfg.data) ? cfg.data : [];
    var title = cfg.title || "Sankey chart";
    var total = data.reduce(function (s, d) { return s + Math.max(0, Number(d.value) || 0); }, 0);
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    root.innerHTML = "";
    root.classList.add("cdz-sankey");
    root.setAttribute("role", "group");
    root.setAttribute("aria-label", title);
    root.setAttribute("tabindex", "0");

    var width = Math.max(320, Math.floor(root.clientWidth || 640));
    var compact = width < 520;
    var W = 640, H = compact ? 300 : 280, pad = { t: 16, r: compact ? 72 : 96, b: 16, l: compact ? 46 : 60 };
    var nodeW = 14, gap = 10;
    var innerH = H - pad.t - pad.b;
    var innerW = W - pad.l - pad.r;
    var usable = innerH - gap * Math.max(0, data.length - 1);
    var valueSum = Math.max(total, 1);
    var minH = 8;
    var heights = data.map(function (d) {
      var v = Math.max(0, Number(d.value) || 0);
      return Math.max(v > 0 ? minH : 4, (v / valueSum) * usable);
    });
    // rescale if min heights overflow
    var hSum = heights.reduce(function (s, h) { return s + h; }, 0);
    var scale = hSum > usable ? usable / hSum : 1;
    heights = heights.map(function (h) { return h * scale; });

    var leftX = pad.l;
    var rightX = pad.l + innerW - nodeW;
    var rightH = Math.max(24, heights.reduce(function (s, h) { return s + h; }, 0) + gap * Math.max(0, data.length - 1));
    var rightY = pad.t + (innerH - rightH) / 2;

    var svg = el("svg", { viewBox: "0 0 " + W + " " + H, className: "cdz-sankey-svg", "aria-hidden": "true", focusable: "false", preserveAspectRatio: "xMidYMid meet" });
    svg.appendChild(el("title", { text: title }));
    var defs = el("defs");
    var lg = el("linearGradient", { id: "cdz-sankey-grad-" + Math.random().toString(36).slice(2,8), x1: "0%", y1: "0%", x2: "100%", y2: "0%" });
    lg.appendChild(el("stop", { offset: "0%", "stop-color": "var(--cdz-sankey-link-start, rgba(37,99,235,.55))" }));
    lg.appendChild(el("stop", { offset: "100%", "stop-color": "var(--cdz-sankey-link-end, rgba(14,165,233,.45))" }));
    defs.appendChild(lg);
    svg.appendChild(defs);

    var linksG = el("g", { className: "cdz-sankey-links" });
    var nodesG = el("g", { className: "cdz-sankey-nodes" });
    var labelsG = el("g", { className: "cdz-sankey-labels" });

    var y = pad.t + (innerH - (heights.reduce(function (s, h) { return s + h; }, 0) + gap * Math.max(0, data.length - 1))) / 2;
    var ry = rightY;
    var active = null;
    var linkEls = [];
    var leftRects = [];

    data.forEach(function (d, i) {
      var v = Math.max(0, Number(d.value) || 0);
      var h = heights[i];
      var color = d.color || "#2563EB";
      var path = el("path", {
        d: linkPath(leftX + nodeW, y, rightX, ry, h, h),
        fill: "url(#" + lg.id + ")",
        className: "cdz-sankey-link",
        "data-index": String(i),
        opacity: v > 0 ? "0.45" : "0.12"
      });
      linksG.appendChild(path);
      linkEls.push(path);

      var lrect = el("rect", {
        x: String(leftX), y: String(y), width: String(nodeW), height: String(h),
        rx: "4", fill: color, className: "cdz-sankey-node", "data-index": String(i)
      });
      nodesG.appendChild(lrect);
      leftRects.push(lrect);

      var lname = el("text", { x: String(leftX - 8), y: String(y + h / 2), "text-anchor": "end", "dominant-baseline": "middle", className: "cdz-sankey-label", text: d.label || "" });
      var lval = el("text", { x: String(leftX + nodeW + 8), y: String(y + h / 2), "text-anchor": "start", "dominant-baseline": "middle", className: "cdz-sankey-val", text: compact && v === 0 ? "" : String(v) });
      labelsG.appendChild(lname);
      labelsG.appendChild(lval);

      [path, lrect, lname, lval].forEach(function (n) {
        n.style.cursor = "pointer";
        n.addEventListener("pointerenter", function () { setActive(i); });
      });

      y += h + gap;
      ry += h + gap;
    });

    var rrect = el("rect", {
      x: String(rightX), y: String(rightY), width: String(nodeW), height: String(Math.max(24, rightH)),
      rx: "4", fill: "var(--cdz-sankey-total, #0F766E)", className: "cdz-sankey-node cdz-sankey-node-total"
    });
    nodesG.appendChild(rrect);
    labelsG.appendChild(el("text", { x: String(rightX + nodeW + 8), y: String(rightY + rightH / 2 - 8), "text-anchor": "start", "dominant-baseline": "middle", className: "cdz-sankey-label", text: "Total" }));
    labelsG.appendChild(el("text", { x: String(rightX + nodeW + 8), y: String(rightY + rightH / 2 + 10), "text-anchor": "start", "dominant-baseline": "middle", className: "cdz-sankey-val cdz-sankey-val-total", text: fmt(total) }));

    svg.appendChild(linksG);
    svg.appendChild(nodesG);
    svg.appendChild(labelsG);

    var tip = el("div", { className: "cdz-sankey-tip", "aria-hidden": "true" });
    var tipLabel = el("div", { className: "cdz-sankey-tip-label" });
    var tipVal = el("div", { className: "cdz-sankey-tip-val" });
    tip.appendChild(tipLabel); tip.appendChild(tipVal);

    function setActive(idx) {
      active = idx;
      linkEls.forEach(function (p, i) {
        var on = active === i;
        var dim = active !== null && !on;
        p.style.opacity = on ? "0.75" : dim ? "0.08" : (Math.max(0, Number(data[i].value) || 0) > 0 ? "0.45" : "0.12");
        leftRects[i].style.opacity = dim ? "0.35" : "1";
      });
      rrect.style.opacity = active !== null ? "0.85" : "1";
      if (active !== null) {
        var d = data[active];
        tipLabel.textContent = d.label || "";
        tipVal.textContent = fmt(d.value) + " submission" + (Number(d.value) === 1 ? "" : "s");
        tip.classList.add("is-visible");
      } else {
        tip.classList.remove("is-visible");
      }
    }

    root.addEventListener("pointerleave", function () { setActive(null); });
    root.addEventListener("keydown", function (e) {
      var next;
      if (e.key === "ArrowDown" || e.key === "ArrowRight") next = active === null ? 0 : (active + 1) % data.length;
      else if (e.key === "ArrowUp" || e.key === "ArrowLeft") next = active === null ? data.length - 1 : (active - 1 + data.length) % data.length;
      else if (e.key === "Escape") { setActive(null); return; }
      else return;
      e.preventDefault(); setActive(next);
    });
    root.addEventListener("blur", function () { setActive(null); });

    var wrap = el("div", { className: "cdz-sankey-wrap" });
    wrap.appendChild(svg);
    wrap.appendChild(tip);
    root.appendChild(wrap);

    if (!reduce) {
      root.classList.add("is-entering");
      requestAnimationFrame(function () { root.classList.add("is-entered"); });
    }
  }

  function bindResize(root) {
    if (!window.ResizeObserver) return;
    var t;
    var ro = new ResizeObserver(function () {
      clearTimeout(t);
      t = setTimeout(function () { init(root); }, 120);
    });
    ro.observe(root);
  }
  function boot() {
    document.querySelectorAll("[data-sankey-chart]").forEach(function (root) {
      init(root);
      if (!root.__cdzSankeyResizeBound) { bindResize(root); root.__cdzSankeyResizeBound = true; }
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
