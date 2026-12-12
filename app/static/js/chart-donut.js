/* Lightweight SVG donut chart for citizen dashboard (no React dependency). */
(function () {
  "use strict";

  function formatFull(n) {
    var num = Number(n) || 0;
    return num.toLocaleString(undefined, { maximumFractionDigits: 2 });
  }

  function sector(c, r0, r1, a0, a1) {
    function pt(r, a) { return (c + r * Math.sin(a)) + "," + (c - r * Math.cos(a)); }
    var large = (a1 - a0) > Math.PI ? 1 : 0;
    if (a1 - a0 >= Math.PI * 2 - 1e-6) {
      var mid = a0 + Math.PI;
      return sector(c, r0, r1, a0, mid) + sector(c, r0, r1, mid, a1);
    }
    var outer = "M" + pt(r1, a0) + "A" + r1 + "," + r1 + " 0 " + large + " 1 " + pt(r1, a1);
    if (r0 <= 0) return outer + "L" + c + "," + c + "Z";
    return outer + "L" + pt(r0, a1) + "A" + r0 + "," + r0 + " 0 " + large + " 0 " + pt(r0, a0) + "Z";
  }

  function el(tag, attrs, children) {
    var ns = "http://www.w3.org/2000/svg";
    var isSvg = /^(svg|g|path|circle|defs|mask|title)$/.test(tag);
    var node = isSvg ? document.createElementNS(ns, tag) : document.createElement(tag);
    attrs = attrs || {};
    Object.keys(attrs).forEach(function (k) {
      var v = attrs[k];
      if (v === null || v === undefined || v === false) return;
      if (k === "className") node.setAttribute("class", v);
      else if (k === "text") node.textContent = v;
      else if (k === "html") node.innerHTML = v;
      else node.setAttribute(k, v);
    });
    (children || []).forEach(function (ch) { if (ch) node.appendChild(ch); });
    return node;
  }

  function init(root) {
    var raw = root.getAttribute("data-donut-chart");
    if (!raw) return;
    var cfg;
    try { cfg = JSON.parse(raw); } catch (e) { return; }
    var sig = raw + "|" + (root.clientWidth || 0);
    if (root.__cdzDonutSig === sig && root.querySelector("svg")) return;
    root.__cdzDonutSig = sig;
    var data = Array.isArray(cfg.data) ? cfg.data : [];
    var title = cfg.title || "Chart";
    var totalLabel = cfg.totalLabel || "Total";
    var containerW = Math.max(160, Math.floor(root.clientWidth || 220));
    var size = Math.max(160, Math.min(Number(cfg.size) || 220, containerW));
    var variant = cfg.variant === "pie" ? "pie" : "donut";
    var activeGrow = 1.06;
    var c = size / 2;
    var r1 = size / 2 / activeGrow - 2;
    var thickness = Number(cfg.thickness) || r1 * 0.32;
    var r0 = variant === "pie" ? 0 : Math.max(8, r1 - thickness);
    var total = data.reduce(function (s, d) { return s + Math.max(0, Number(d.value) || 0); }, 0);
    var uid = "donut-" + Math.random().toString(36).slice(2, 9);
    var active = null;
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    function pct(v) { return total ? Math.round((Math.max(0, v) / total) * 100) + "%" : "0%"; }

    root.innerHTML = "";
    root.classList.add("cdz-donut-v2");
    root.setAttribute("role", "group");
    root.setAttribute("aria-label", title + ". Use arrow keys to read each slice.");
    root.setAttribute("tabindex", "0");

    var chartWrap = el("div", { className: "cdz-donut-v2-chart", style: "--cdz-donut-size:" + size + "px;" });
    var svg = el("svg", { viewBox: "0 0 " + size + " " + size, "aria-hidden": "true", className: "cdz-donut-v2-svg", focusable: "false" });
    svg.appendChild(el("title", { text: title }));

    var maskR = (r1 + r0) / 2;
    var maskW = r1 - r0 + 8;
    var defs = el("defs");
    var mask = el("mask", { id: uid + "-mask" });
    var maskCircle = el("circle", {
      cx: String(c), cy: String(c), r: String(maskR), fill: "none", stroke: "white",
      "stroke-width": String(maskW), transform: "rotate(-90 " + c + " " + c + ")",
      "stroke-dasharray": String(2 * Math.PI * maskR),
      "stroke-dashoffset": reduce ? "0" : String(2 * Math.PI * maskR)
    });
    mask.appendChild(maskCircle);
    defs.appendChild(mask);
    svg.appendChild(defs);

    var g = el("g", { mask: "url(#" + uid + "-mask)" });
    var cursor = 0;
    var slices = data.map(function (d, i) {
      var val = Math.max(0, Number(d.value) || 0);
      var a0 = cursor;
      cursor += total ? (val / total) * Math.PI * 2 : 0;
      var path = el("path", {
        d: sector(c, r0, r1, a0, cursor),
        fill: d.color || "#2563EB",
        stroke: "var(--cdz-donut-sep, #fff)",
        "stroke-width": "2",
        "stroke-linejoin": "round",
        className: "cdz-donut-v2-slice",
        "data-index": String(i)
      });
      path.style.transformBox = "view-box";
      path.style.transformOrigin = c + "px " + c + "px";
      g.appendChild(path);
      return { d: d, value: val, path: path, color: d.color || "#2563EB" };
    });
    svg.appendChild(g);
    chartWrap.appendChild(svg);

    var readout = el("div", { className: "cdz-donut-v2-readout" + (variant === "pie" ? " is-pie" : "") });
    var readoutVal = el("div", { className: "cdz-donut-v2-value", text: formatFull(total) });
    var readoutLabel = el("div", { className: "cdz-donut-v2-label", text: totalLabel });
    readout.appendChild(readoutVal);
    readout.appendChild(readoutLabel);
    if (variant === "donut") chartWrap.appendChild(readout);

    var legend = el("div", { className: "cdz-donut-v2-legend", "aria-label": title + " legend" });
    slices.forEach(function (s, i) {
      var item = el("div", { className: "cdz-donut-v2-legend-item", "data-index": String(i) });
      item.appendChild(el("span", { className: "cdz-donut-v2-dot", style: "background:" + s.color }));
      item.appendChild(el("span", { className: "cdz-donut-v2-legend-name", text: s.d.label || "Slice" }));
      var valWrap = el("span", { className: "cdz-donut-v2-legend-val" });
      valWrap.appendChild(document.createTextNode(formatFull(s.value) + " "));
      var small = el("small", { text: "(" + pct(s.value) + ")" });
      valWrap.appendChild(small);
      item.appendChild(valWrap);
      item.addEventListener("mouseenter", function () { setActive(i); });
      item.addEventListener("mouseleave", function () { setActive(null); });
      legend.appendChild(item);
    });

    var tableWrap = el("div", { className: "cdz-sr-only" });
    var table = document.createElement("table");
    var cap = document.createElement("caption"); cap.textContent = title; table.appendChild(cap);
    var thead = document.createElement("thead"); var hr = document.createElement("tr");
    ["Slice","Value","Share"].forEach(function (h) { var th=document.createElement("th"); th.scope="col"; th.textContent=h; hr.appendChild(th); });
    thead.appendChild(hr); table.appendChild(thead);
    var tbody = document.createElement("tbody");
    slices.forEach(function (s) {
      var tr = document.createElement("tr");
      [s.d.label || "", formatFull(s.value), pct(s.value)].forEach(function (v) { var td=document.createElement("td"); td.textContent=v; tr.appendChild(td); });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody); tableWrap.appendChild(table);

    function setActive(idx) {
      active = idx;
      slices.forEach(function (s, i) {
        var on = active === i;
        var dim = active !== null && !on;
        s.path.style.opacity = dim ? "0.35" : "1";
        s.path.style.transform = on && !reduce ? "scale(" + activeGrow + ")" : "scale(1)";
        var li = legend.querySelector('[data-index="' + i + '"]');
        if (li) li.classList.toggle("is-active", on);
        if (li) li.classList.toggle("is-dim", dim);
      });
      if (active === null) {
        readoutVal.textContent = formatFull(total);
        readoutLabel.textContent = totalLabel;
      } else {
        var s = slices[active];
        readoutVal.textContent = formatFull(s.value);
        readoutLabel.textContent = (s.d.label || "Slice") + " · " + pct(s.value);
      }
      readout.classList.remove("is-swapping");
      void readout.offsetWidth;
      readout.classList.add("is-swapping");
    }

    svg.addEventListener("pointerleave", function () { setActive(null); });
    slices.forEach(function (s, i) {
      s.path.addEventListener("pointerenter", function () { setActive(i); });
    });
    root.addEventListener("keydown", function (e) {
      var k = e.key;
      var next;
      if (k === "ArrowRight" || k === "ArrowDown") next = active === null ? 0 : (active + 1) % slices.length;
      else if (k === "ArrowLeft" || k === "ArrowUp") next = active === null ? slices.length - 1 : (active - 1 + slices.length) % slices.length;
      else if (k === "Home") next = 0;
      else if (k === "End") next = slices.length - 1;
      else if (k === "Escape") { setActive(null); return; }
      else return;
      e.preventDefault();
      setActive(next);
    });
    root.addEventListener("blur", function () { setActive(null); });

    var body = el("div", { className: "cdz-donut-v2-body" });
    body.appendChild(chartWrap);
    if (variant === "pie") body.appendChild(readout);
    body.appendChild(legend);
    root.appendChild(body);
    root.appendChild(tableWrap);

    // reveal animation
    if (!reduce) {
      requestAnimationFrame(function () {
        maskCircle.style.transition = "stroke-dashoffset 900ms cubic-bezier(.22,1,.36,1)";
        maskCircle.setAttribute("stroke-dashoffset", "0");
      });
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
    document.querySelectorAll("[data-donut-chart]").forEach(function (root) {
      init(root);
      if (!root.__cdzDonutResizeBound) { bindResize(root); root.__cdzDonutResizeBound = true; }
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
