// -----------------------------------------------------------------------------
// Kruzhok Movement teams graph: the dashboard view (canvas and panels)
//
// Alexey Fedoseev <aleksey@fedoseev.net>, 2026
// -----------------------------------------------------------------------------

(function () {
  'use strict';

  // the picture of plot_graph() and the colours of match-teams.py
  var VERTEX_BASE = 20;          // vertex_size = 20 + 5 * (size - 2), a diameter
  var VERTEX_STEP = 5;
  var VERTEX_MIN_TEAM = 2;
  var EDGE_BASE = 1;             // edge_width = 1 + 4 * (weight - 1)
  var EDGE_STEP = 4;
  var EDGE_RGB = '0, 0, 0';      // EDGES_COLOR #00000088
  var EDGE_ALPHA = 0x88 / 0xff;
  var LABEL_COLOR = 'rgba(0, 0, 0, ' + EDGE_ALPHA + ')';  // LABELS_COLOR #00000088
  var OUTLINE_COLOR = '#000000';
  var SELECT_COLOR = '#7a16ff';
  var BACKGROUND = '#ffffff';

  var MIN_RADIUS_PX = 1;
  var NODE_EXACT_MAX = 2000;     // fewer teams on screen: drawn one by one, as igraph does
  var OUTLINE_MIN_RADIUS_PX = 3;
  var LABEL_MIN_RADIUS_PX = 8;
  var LABEL_MAX = 1500;
  var LABEL_FONT = '11px Inter, system-ui, sans-serif';
  var ARROW_MIN_LENGTH_PX = 48;
  var ARROW_SIZE_PX = 7;
  var ARROW_MAX = 3000;
  var EDGE_CHUNK = 4096;
  var MIN_EDGE_ALPHA = 0.02;
  var DIM_ALPHA = 0.12;
  var SELECT_RING_PX = 3;
  var SELECT_WIDTH_PX = 2;
  var HIT_TOLERANCE_PX = 4;
  var CLICK_TOLERANCE_PX = 4;
  var GRID_CELLS = 64;
  var FIT_PADDING_PX = 24;
  var ZOOM_STEP = 1.5;
  var WHEEL_ZOOM = 0.002;
  var WHEEL_LINE_PX = 16;
  var MIN_ZOOM_OUT = 4;          // times below the fit scale
  var MAX_SCALE = 8;             // screen px per picture unit
  var PAN_STEP_PX = 80;
  var IDLE_REDRAW_MS = 120;
  var SLOW_FRAME_MS = 30;
  var FLY_MS = 300;
  var FLY_RADIUS_PX = 14;
  var SEARCH_MIN = 2;
  var SEARCH_MAX = 30;
  var LINKS_MAX = 200;
  var TOOLTIP_OFFSET_PX = 14;
  var BAR_SPAN = 80;             // % of the row for the longest bar, the rest for its value
  var DAY_MS = 86400000;
  var PNG_NAME = 'kruzhok-graph.png';

  var data = window.KRUZHOK_DATA;
  var M = window.KruzhokModel;
  var S = window.KruzhokStrings;

  function el(id) {
    return document.getElementById(id);
  }

  // data strings go to the page only as text
  function make(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) {
      e.className = cls;
    }
    if (text !== undefined) {
      e.textContent = text;
    }
    return e;
  }

  function dot(color) {
    var d = make('span', 'dot');
    d.style.background = color;
    return d;
  }

  function strings() {
    return S[state.lang] || S[data.languages[0]];
  }

  // a page text of the current language, {0}, {1}... replaced by the arguments
  function t(key) {
    var table = strings();
    var text = key in table ? table[key] : S[data.languages[0]][key];
    var args = arguments;
    return String(text).replace(/\{(\d+)\}/g, function (m, k) {
      return String(args[Number(k) + 1]);
    });
  }

  // a data text: {language: text}
  function tr(texts) {
    return texts[state.lang] !== undefined ? texts[state.lang] : texts[data.languages[0]];
  }

  function fmt(n) {
    return Number(n).toLocaleString(t('locale'));
  }

  function dateText(days) {
    return new Date(days * DAY_MS).toLocaleDateString(
      t('locale'), Object.assign({timeZone: 'UTC'}, strings().dateOptions));
  }

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  if (!data || !M || !S) {
    var message = el('message');
    message.textContent = S ? S.ru.noData : 'No data: build data.js with build-dashboard.py';
    message.hidden = false;
    return;
  }

  var prep = M.prepare(data);
  var state = M.decodeState(data, prep, location.hash.slice(1));
  var regionNames = {};
  data.regions.forEach(function (r) { regionNames[r.code] = r.name; });
  var radii = new Float32Array(prep.n);
  var maxRadius = 0;
  for (var ri = 0; ri < prep.n; ri++) {
    radii[ri] = (VERTEX_BASE + VERTEX_STEP * (data.nodes.size[ri] - VERTEX_MIN_TEAM)) / 2;
    maxRadius = Math.max(maxRadius, radii[ri]);
  }
  var adjacency = buildAdjacency();
  var edgeCounts = {single: 0, selection: 0};
  for (var ej = 0; ej < prep.m; ej++) {
    edgeCounts.single += data.edges.w[ej] < data.teamSize ? 1 : 0;
    edgeCounts.selection += data.edges.sel[ej];
  }
  var edgeBuckets = buildEdgeBuckets();
  var lowerNames = null;

  var vis = null;
  var layout = null;
  var colors = null;
  var selected = -1;
  var canvas = el('graph');
  var ctx = canvas.getContext('2d');
  var view = {width: 0, height: 0, dpr: 1, scale: 1, tx: 0, ty: 0, fitScale: 1, fitted: false};
  var snap = {canvas: document.createElement('canvas'), scale: 1, tx: 0, ty: 0, valid: false};
  var frameRequested = false;
  var pendingFull = false;
  var idleTimer = null;
  var lastRenderMs = 0;
  var flight = null;
  var layerButtons = [];

  // ---------------------------------------------------------------------------
  // Graph structure and layout
  // ---------------------------------------------------------------------------

  function buildAdjacency() {
    var start = new Int32Array(prep.n + 1);
    var src = data.edges.src;
    var dst = data.edges.dst;
    for (var j = 0; j < prep.m; j++) {
      start[src[j] + 1]++;
      start[dst[j] + 1]++;
    }
    for (var i = 0; i < prep.n; i++) {
      start[i + 1] += start[i];
    }
    var fill = start.slice(0, prep.n);
    var list = new Int32Array(2 * prep.m);
    for (j = 0; j < prep.m; j++) {
      list[fill[src[j]]++] = j;
      list[fill[dst[j]]++] = j;
    }
    return {start: start, list: list};
  }

  // edges by weight: one stroke style per bucket
  function buildEdgeBuckets() {
    var w = data.edges.w;
    var order = [];
    for (var j = 0; j < prep.m; j++) {
      order.push(j);
    }
    order.sort(function (a, b) { return w[a] - w[b]; });
    var buckets = [];
    for (var q = 0; q < order.length; q++) {
      if (q === 0 || w[order[q]] !== w[order[q - 1]]) {
        buckets.push({w: w[order[q]], from: q, to: q + 1});
      } else {
        buckets[buckets.length - 1].to = q + 1;
      }
    }
    return {order: Int32Array.from(order), buckets: buckets};
  }

  function buildLayout() {
    var v = M.activeView(prep, state);
    var x = new Float32Array(prep.n).fill(NaN);
    var y = new Float32Array(prep.n).fill(NaN);
    var picture = data.picture;
    if (v) {
      v.nodes.forEach(function (node, k) {
        x[node] = v.x[k];
        y[node] = v.y[k];
      });
      picture = v.picture;
    } else {
      x.set(data.nodes.x);
      y.set(data.nodes.y);
    }
    var cell = picture / GRID_CELLS;
    var cells = [];
    for (var c = 0; c < GRID_CELLS * GRID_CELLS; c++) {
      cells.push([]);
    }
    for (var i = 0; i < prep.n; i++) {
      if (!isNaN(x[i])) {
        cells[gridCell(y[i], cell) * GRID_CELLS + gridCell(x[i], cell)].push(i);
      }
    }
    layout = {view: v, x: x, y: y, picture: picture, cell: cell, cells: cells};
  }

  function gridCell(coord, cell) {
    return clamp(Math.floor(coord / cell), 0, GRID_CELLS - 1);
  }

  function buildColors() {
    var list;
    var index;
    if (state.scheme === 'sex') {
      list = data.palettes.sex;
      index = data.nodes.sexColor;
    } else if (state.scheme === 'reg') {
      list = data.palettes.reg;
      index = data.nodes.regColor;
    } else {
      list = data.origins.map(function (o) { return o.color; });
      index = prep.origin;
    }
    colors = {list: list, index: index};
  }

  // ---------------------------------------------------------------------------
  // Camera
  // ---------------------------------------------------------------------------

  function fit() {
    var minx = Infinity;
    var miny = Infinity;
    var maxx = -Infinity;
    var maxy = -Infinity;
    for (var i = 0; i < prep.n; i++) {
      if (vis.nodes[i] && !isNaN(layout.x[i])) {
        minx = Math.min(minx, layout.x[i] - radii[i]);
        maxx = Math.max(maxx, layout.x[i] + radii[i]);
        miny = Math.min(miny, layout.y[i] - radii[i]);
        maxy = Math.max(maxy, layout.y[i] + radii[i]);
      }
    }
    if (minx > maxx) {
      minx = miny = 0;
      maxx = maxy = layout.picture;
    }
    var w = Math.max(1, view.width - 2 * FIT_PADDING_PX);
    var h = Math.max(1, view.height - 2 * FIT_PADDING_PX);
    view.scale = Math.min(MAX_SCALE, w / Math.max(1, maxx - minx), h / Math.max(1, maxy - miny));
    view.fitScale = view.scale;
    view.tx = view.width / 2 - (minx + maxx) / 2 * view.scale;
    view.ty = view.height / 2 - (miny + maxy) / 2 * view.scale;
    view.fitted = true;
    flight = null;
    requestFrame(true);
  }

  function zoomAt(px, py, factor) {
    var s = clamp(view.scale * factor, view.fitScale / MIN_ZOOM_OUT, MAX_SCALE);
    var f = s / view.scale;
    view.tx = px - (px - view.tx) * f;
    view.ty = py - (py - view.ty) * f;
    view.scale = s;
    flight = null;
    requestFrame(false);
  }

  function pan(dx, dy) {
    view.tx += dx;
    view.ty += dy;
    flight = null;
    requestFrame(false);
  }

  function flyTo(i) {
    var s = clamp(Math.max(view.scale, FLY_RADIUS_PX / radii[i]), view.fitScale, MAX_SCALE);
    var from = {scale: view.scale, cx: (view.width / 2 - view.tx) / view.scale,
                cy: (view.height / 2 - view.ty) / view.scale};
    var started = performance.now();
    flight = {};
    var current = flight;
    function step(now) {
      if (flight !== current) {
        return;
      }
      var t = clamp((now - started) / FLY_MS, 0, 1);
      var e = t * (2 - t);
      var scale = from.scale + (s - from.scale) * e;
      var cx = from.cx + (layout.x[i] - from.cx) * e;
      var cy = from.cy + (layout.y[i] - from.cy) * e;
      view.scale = scale;
      view.tx = view.width / 2 - cx * scale;
      view.ty = view.height / 2 - cy * scale;
      if (t < 1) {
        requestFrame(false);
        requestAnimationFrame(step);
      } else {
        flight = null;
        requestFrame(true);
      }
    }
    requestAnimationFrame(step);
  }

  function resize() {
    var rect = el('map').getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) {
      return;
    }
    var cx = (view.width / 2 - view.tx) / view.scale;
    var cy = (view.height / 2 - view.ty) / view.scale;
    view.dpr = window.devicePixelRatio || 1;
    view.width = rect.width;
    view.height = rect.height;
    canvas.width = Math.round(rect.width * view.dpr);
    canvas.height = Math.round(rect.height * view.dpr);
    snap.valid = false;
    if (!view.fitted) {
      if (vis) {
        fit();
      }
      return;
    }
    view.tx = view.width / 2 - cx * view.scale;
    view.ty = view.height / 2 - cy * view.scale;
    requestFrame(true);
  }

  // ---------------------------------------------------------------------------
  // Drawing
  // ---------------------------------------------------------------------------

  // a camera move draws the last picture scaled when the graph is slow to draw
  function requestFrame(full) {
    pendingFull = pendingFull || full;
    if (frameRequested) {
      return;
    }
    frameRequested = true;
    requestAnimationFrame(function () {
      frameRequested = false;
      var doFull = pendingFull || !snap.valid;
      pendingFull = false;
      if (doFull) {
        render();
      } else {
        drawSnapshot();
        clearTimeout(idleTimer);
        idleTimer = setTimeout(function () { requestFrame(true); }, IDLE_REDRAW_MS);
      }
    });
  }

  function render() {
    var started = performance.now();
    ctx.setTransform(view.dpr, 0, 0, view.dpr, 0, 0);
    ctx.globalAlpha = 1;
    ctx.fillStyle = BACKGROUND;
    ctx.fillRect(0, 0, view.width, view.height);
    if (vis && layout) {
      var focus = focusMask();
      drawEdges(focus, false);
      drawNodes(focus, false);
      if (focus) {
        drawEdges(focus, true);
        drawNodes(focus, true);
      }
      drawArrows(focus);
      drawLabels(focus);
      drawSelection();
    }
    lastRenderMs = performance.now() - started;
    saveSnapshot();
  }

  function saveSnapshot() {
    if (lastRenderMs < SLOW_FRAME_MS) {
      snap.valid = false;
      return;
    }
    snap.canvas.width = canvas.width;
    snap.canvas.height = canvas.height;
    snap.canvas.getContext('2d').drawImage(canvas, 0, 0);
    snap.scale = view.scale;
    snap.tx = view.tx;
    snap.ty = view.ty;
    snap.valid = true;
  }

  function drawSnapshot() {
    var r = view.scale / snap.scale;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.fillStyle = BACKGROUND;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(snap.canvas, (view.tx - snap.tx * r) * view.dpr, (view.ty - snap.ty * r) * view.dpr,
                  snap.canvas.width * r, snap.canvas.height * r);
  }

  // the selected team and its visible neighbours
  function focusMask() {
    if (selected < 0 || !vis.nodes[selected]) {
      return null;
    }
    var nodes = new Uint8Array(prep.n);
    nodes[selected] = 1;
    eachVisibleLink(selected, function (j, other) { nodes[other] = 1; });
    return {nodes: nodes, center: selected};
  }

  function eachVisibleLink(i, fn) {
    for (var q = adjacency.start[i]; q < adjacency.start[i + 1]; q++) {
      var j = adjacency.list[q];
      if (vis.edges[j]) {
        fn(j, data.edges.src[j] === i ? data.edges.dst[j] : data.edges.src[j]);
      }
    }
  }

  function edgeWidthPx(w) {
    return (EDGE_BASE + EDGE_STEP * (w - 1)) * view.scale;
  }

  // a line thinner than a pixel is drawn as a pixel with less alpha
  function edgeStroke(w, dim) {
    var px = edgeWidthPx(w);
    var alpha = EDGE_ALPHA * Math.min(1, px) * (dim ? DIM_ALPHA : 1);
    ctx.strokeStyle = 'rgba(' + EDGE_RGB + ', ' + Math.max(MIN_EDGE_ALPHA, alpha) + ')';
    ctx.fillStyle = ctx.strokeStyle;
    ctx.lineWidth = Math.max(1, px);
  }

  function outside(x1, y1, x2, y2) {
    return (x1 < 0 && x2 < 0) || (y1 < 0 && y2 < 0) ||
           (x1 > view.width && x2 > view.width) || (y1 > view.height && y2 > view.height);
  }

  function drawEdges(focus, highlighted) {
    var x = layout.x;
    var y = layout.y;
    var src = data.edges.src;
    var dst = data.edges.dst;
    var s = view.scale;
    edgeBuckets.buckets.forEach(function (b) {
      edgeStroke(b.w, focus && !highlighted);
      ctx.beginPath();
      var count = 0;
      for (var q = b.from; q < b.to; q++) {
        var j = edgeBuckets.order[q];
        if (!vis.edges[j]) {
          continue;
        }
        var a = src[j];
        var c = dst[j];
        if (highlighted && a !== focus.center && c !== focus.center) {
          continue;
        }
        var x1 = x[a] * s + view.tx;
        var y1 = y[a] * s + view.ty;
        var x2 = x[c] * s + view.tx;
        var y2 = y[c] * s + view.ty;
        if (outside(x1, y1, x2, y2)) {
          continue;
        }
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
        if (++count === EDGE_CHUNK) {
          ctx.stroke();
          ctx.beginPath();
          count = 0;
        }
      }
      ctx.stroke();
    });
  }

  function nodeOnScreen(i, r) {
    var px = layout.x[i] * view.scale + view.tx;
    var py = layout.y[i] * view.scale + view.ty;
    return px + r >= 0 && py + r >= 0 && px - r <= view.width && py - r <= view.height;
  }

  function drawNodes(focus, highlighted) {
    var groups = colors.list.map(function () { return []; });
    var outlined = false;
    for (var i = 0; i < prep.n; i++) {
      if (!vis.nodes[i] || (focus && highlighted !== !!focus.nodes[i])) {
        continue;
      }
      var r = Math.max(MIN_RADIUS_PX, radii[i] * view.scale);
      if (!nodeOnScreen(i, r)) {
        continue;
      }
      groups[colors.index[i]].push(i);
      outlined = outlined || r >= OUTLINE_MIN_RADIUS_PX;
    }
    ctx.globalAlpha = focus && !highlighted ? DIM_ALPHA : 1;
    var onScreen = groups.reduce(function (sum, nodes) { return sum + nodes.length; }, 0);
    if (onScreen <= NODE_EXACT_MAX) {
      // in the index order, each frame over its own fill
      groups.reduce(function (all, nodes) { return all.concat(nodes); }, [])
        .sort(function (a, b) { return a - b; })
        .forEach(function (n) {
          ctx.fillStyle = colors.list[colors.index[n]];
          ctx.beginPath();
          nodePath(n);
          ctx.fill();
          if (radii[n] * view.scale >= OUTLINE_MIN_RADIUS_PX) {
            ctx.strokeStyle = OUTLINE_COLOR;
            ctx.lineWidth = clamp(view.scale, 0.5, 1);
            ctx.stroke();
          }
        });
      ctx.globalAlpha = 1;
      return;
    }
    groups.forEach(function (nodes, g) {
      if (nodes.length === 0) {
        return;
      }
      ctx.fillStyle = colors.list[g];
      ctx.beginPath();
      nodes.forEach(nodePath);
      ctx.fill();
    });
    if (outlined) {
      // the vertex frame of igraph, 1 picture unit
      ctx.strokeStyle = OUTLINE_COLOR;
      ctx.lineWidth = clamp(view.scale, 0.5, 1);
      ctx.beginPath();
      groups.forEach(function (nodes) {
        nodes.forEach(function (n) {
          if (radii[n] * view.scale >= OUTLINE_MIN_RADIUS_PX) {
            nodePath(n);
          }
        });
      });
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }

  function nodePath(i) {
    var r = Math.max(MIN_RADIUS_PX, radii[i] * view.scale);
    var px = layout.x[i] * view.scale + view.tx;
    var py = layout.y[i] * view.scale + view.ty;
    ctx.moveTo(px + r, py);
    ctx.arc(px, py, r, 0, 2 * Math.PI);
  }

  // edges go from the earlier team to the later one
  function drawArrows(focus) {
    var drawn = 0;
    var src = data.edges.src;
    var dst = data.edges.dst;
    for (var j = 0; j < prep.m && drawn < ARROW_MAX; j++) {
      if (!vis.edges[j] || (focus && src[j] !== focus.center && dst[j] !== focus.center)) {
        continue;
      }
      var x1 = layout.x[src[j]] * view.scale + view.tx;
      var y1 = layout.y[src[j]] * view.scale + view.ty;
      var x2 = layout.x[dst[j]] * view.scale + view.tx;
      var y2 = layout.y[dst[j]] * view.scale + view.ty;
      var len = Math.sqrt((x2 - x1) * (x2 - x1) + (y2 - y1) * (y2 - y1));
      if (len < ARROW_MIN_LENGTH_PX || x2 < 0 || y2 < 0 || x2 > view.width || y2 > view.height) {
        continue;
      }
      edgeStroke(data.edges.w[j], false);
      var size = ARROW_SIZE_PX + ctx.lineWidth;
      var ux = (x2 - x1) / len;
      var uy = (y2 - y1) / len;
      var r = Math.max(MIN_RADIUS_PX, radii[dst[j]] * view.scale);
      var tipx = x2 - ux * r;
      var tipy = y2 - uy * r;
      ctx.beginPath();
      ctx.moveTo(tipx, tipy);
      ctx.lineTo(tipx - ux * size - uy * size / 2, tipy - uy * size + ux * size / 2);
      ctx.lineTo(tipx - ux * size + uy * size / 2, tipy - uy * size - ux * size / 2);
      ctx.closePath();
      ctx.fill();
      drawn++;
    }
  }

  function teamLabel(i) {
    var name = data.nodes.name[i];
    return name.length < data.nameLimit ? name : name.slice(0, data.nameLimit) + '...';
  }

  function drawLabels(focus) {
    if (!data.names) {
      return;
    }
    ctx.font = LABEL_FONT;
    ctx.fillStyle = LABEL_COLOR;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    var drawn = 0;
    for (var i = 0; i < prep.n && drawn < LABEL_MAX; i++) {
      if (!vis.nodes[i] || (focus && !focus.nodes[i])) {
        continue;
      }
      var r = radii[i] * view.scale;
      if (r < LABEL_MIN_RADIUS_PX || !nodeOnScreen(i, r)) {
        continue;
      }
      ctx.fillText(teamLabel(i), layout.x[i] * view.scale + view.tx,
                   layout.y[i] * view.scale + view.ty);
      drawn++;
    }
  }

  function drawSelection() {
    if (selected < 0 || isNaN(layout.x[selected])) {
      return;
    }
    var r = Math.max(MIN_RADIUS_PX, radii[selected] * view.scale) + SELECT_RING_PX;
    ctx.strokeStyle = SELECT_COLOR;
    ctx.lineWidth = SELECT_WIDTH_PX;
    ctx.beginPath();
    ctx.arc(layout.x[selected] * view.scale + view.tx, layout.y[selected] * view.scale + view.ty,
            r, 0, 2 * Math.PI);
    ctx.stroke();
  }

  // ---------------------------------------------------------------------------
  // Pointer and keys
  // ---------------------------------------------------------------------------

  function hitTest(px, py) {
    var wx = (px - view.tx) / view.scale;
    var wy = (py - view.ty) / view.scale;
    var tol = HIT_TOLERANCE_PX / view.scale;
    var minr = MIN_RADIUS_PX / view.scale;
    var reach = Math.max(maxRadius, minr) + tol;
    var x0 = gridCell(wx - reach, layout.cell);
    var x1 = gridCell(wx + reach, layout.cell);
    var y0 = gridCell(wy - reach, layout.cell);
    var y1 = gridCell(wy + reach, layout.cell);
    var best = -1;
    var bestDist = Infinity;
    for (var cy = y0; cy <= y1; cy++) {
      for (var cx = x0; cx <= x1; cx++) {
        var cell = layout.cells[cy * GRID_CELLS + cx];
        for (var k = 0; k < cell.length; k++) {
          var i = cell[k];
          if (!vis.nodes[i]) {
            continue;
          }
          var d = Math.sqrt((layout.x[i] - wx) * (layout.x[i] - wx) +
                            (layout.y[i] - wy) * (layout.y[i] - wy));
          if (d <= Math.max(radii[i], minr) + tol && d < bestDist) {
            best = i;
            bestDist = d;
          }
        }
      }
    }
    return best;
  }

  var pointers = {};
  var pointerCount = 0;
  var drag = null;

  function pointerPos(e) {
    var rect = canvas.getBoundingClientRect();
    return {x: e.clientX - rect.left, y: e.clientY - rect.top};
  }

  function pinchInfo() {
    var ps = Object.keys(pointers).map(function (k) { return pointers[k]; });
    return {cx: (ps[0].x + ps[1].x) / 2, cy: (ps[0].y + ps[1].y) / 2,
            dist: Math.max(1, Math.sqrt((ps[0].x - ps[1].x) * (ps[0].x - ps[1].x) +
                                        (ps[0].y - ps[1].y) * (ps[0].y - ps[1].y)))};
  }

  canvas.addEventListener('pointerdown', function (e) {
    canvas.setPointerCapture(e.pointerId);
    var p = pointerPos(e);
    pointers[e.pointerId] = p;
    pointerCount++;
    if (pointerCount === 1) {
      drag = {x0: p.x, y0: p.y, moved: false, pinch: null};
    } else if (drag) {
      drag.moved = true;
      drag.pinch = pinchInfo();
    }
    canvas.classList.add('dragging');
    hideTooltip();
  });

  canvas.addEventListener('pointermove', function (e) {
    var p = pointerPos(e);
    var last = pointers[e.pointerId];
    if (!last) {
      hover(p.x, p.y);
      return;
    }
    pointers[e.pointerId] = p;
    if (pointerCount >= 2 && drag && drag.pinch) {
      var now = pinchInfo();
      pan(now.cx - drag.pinch.cx, now.cy - drag.pinch.cy);
      zoomAt(now.cx, now.cy, now.dist / drag.pinch.dist);
      drag.pinch = now;
      return;
    }
    if (drag && Math.abs(p.x - drag.x0) + Math.abs(p.y - drag.y0) > CLICK_TOLERANCE_PX) {
      drag.moved = true;
    }
    pan(p.x - last.x, p.y - last.y);
  });

  function pointerEnd(e) {
    if (!pointers[e.pointerId]) {
      return;
    }
    delete pointers[e.pointerId];
    pointerCount--;
    if (drag && drag.pinch && pointerCount === 1) {
      drag.pinch = null;
    }
    if (pointerCount === 0) {
      canvas.classList.remove('dragging');
      if (drag && !drag.moved && e.type === 'pointerup') {
        var p = pointerPos(e);
        selectNode(hitTest(p.x, p.y), false);
      }
      drag = null;
    }
  }
  canvas.addEventListener('pointerup', pointerEnd);
  canvas.addEventListener('pointercancel', pointerEnd);
  canvas.addEventListener('pointerleave', function () {
    if (pointerCount === 0) {
      hideTooltip();
    }
  });

  canvas.addEventListener('wheel', function (e) {
    e.preventDefault();
    var dy = e.deltaY * (e.deltaMode === 1 ? WHEEL_LINE_PX : e.deltaMode === 2 ? view.height : 1);
    var p = pointerPos(e);
    zoomAt(p.x, p.y, Math.exp(-dy * WHEEL_ZOOM));
  }, {passive: false});

  canvas.addEventListener('dblclick', function (e) {
    var p = pointerPos(e);
    zoomAt(p.x, p.y, ZOOM_STEP);
  });

  canvas.addEventListener('keydown', function (e) {
    var handled = true;
    if (e.key === '+' || e.key === '=') {
      zoomAt(view.width / 2, view.height / 2, ZOOM_STEP);
    } else if (e.key === '-') {
      zoomAt(view.width / 2, view.height / 2, 1 / ZOOM_STEP);
    } else if (e.key === '0') {
      fit();
    } else if (e.key === 'ArrowLeft') {
      pan(PAN_STEP_PX, 0);
    } else if (e.key === 'ArrowRight') {
      pan(-PAN_STEP_PX, 0);
    } else if (e.key === 'ArrowUp') {
      pan(0, PAN_STEP_PX);
    } else if (e.key === 'ArrowDown') {
      pan(0, -PAN_STEP_PX);
    } else if (e.key === 'Escape') {
      selectNode(-1, false);
    } else {
      handled = false;
    }
    if (handled) {
      e.preventDefault();
    }
  });

  el('zoom-in').addEventListener('click', function () {
    zoomAt(view.width / 2, view.height / 2, ZOOM_STEP);
  });
  el('zoom-out').addEventListener('click', function () {
    zoomAt(view.width / 2, view.height / 2, 1 / ZOOM_STEP);
  });
  el('zoom-fit').addEventListener('click', fit);

  // ---------------------------------------------------------------------------
  // Tooltip, team card and search
  // ---------------------------------------------------------------------------

  function teamTitle(i) {
    return data.names ? data.nodes.name[i] : t('team');
  }

  function eventDate(i) {
    return data.events.date[data.nodes.event[i]];
  }

  function hover(px, py) {
    var i = hitTest(px, py);
    if (i < 0) {
      hideTooltip();
      return;
    }
    var tip = el('tooltip');
    tip.textContent = '';
    tip.appendChild(make('strong', null, teamTitle(i)));
    var origin = make('div');
    origin.appendChild(dot(data.origins[prep.origin[i]].color));
    origin.appendChild(document.createTextNode(' ' + tr(data.origins[prep.origin[i]].title)));
    tip.appendChild(origin);
    tip.appendChild(make('div', null, data.events.name[data.nodes.event[i]]));
    tip.appendChild(make('div', 'muted', t('tooltip.size', dateText(eventDate(i)),
                                           data.nodes.size[i])));
    tip.hidden = false;
    var left = px + TOOLTIP_OFFSET_PX;
    var top = py + TOOLTIP_OFFSET_PX;
    if (left + tip.offsetWidth > view.width) {
      left = Math.max(0, px - TOOLTIP_OFFSET_PX - tip.offsetWidth);
    }
    if (top + tip.offsetHeight > view.height) {
      top = Math.max(0, py - TOOLTIP_OFFSET_PX - tip.offsetHeight);
    }
    tip.style.left = left + 'px';
    tip.style.top = top + 'px';
  }

  function hideTooltip() {
    el('tooltip').hidden = true;
  }

  function selectNode(i, fly) {
    selected = i;
    renderCard();
    if (i >= 0 && fly && !isNaN(layout.x[i])) {
      flyTo(i);
    }
    requestFrame(true);
  }

  function renderCard() {
    var card = el('card');
    card.textContent = '';
    if (selected < 0) {
      card.hidden = true;
      return;
    }
    card.hidden = false;
    var i = selected;
    var nodes = data.nodes;
    var origin = data.origins[prep.origin[i]];
    var head = make('div', 'card-head');
    head.appendChild(make('h3', null, teamTitle(i)));
    var close = make('button', null, '×');
    close.type = 'button';
    close.title = t('close');
    close.addEventListener('click', function () { selectNode(-1, false); });
    head.appendChild(close);
    card.appendChild(head);
    var line = make('p');
    line.appendChild(dot(origin.color));
    line.appendChild(document.createTextNode(' ' + tr(origin.title)));
    card.appendChild(line);
    card.appendChild(make('p', null, data.events.name[nodes.event[i]]));
    card.appendChild(make('p', 'muted', t('card.date', dateText(eventDate(i)))));
    var size = nodes.size[i];
    var unknown = size - nodes.sexKnown[i];
    var male = nodes.sexKnown[i] - nodes.fem[i];
    card.appendChild(make('p', null, unknown > 0 ?
                          t('card.sizeUnknown', size, male, nodes.fem[i], unknown) :
                          t('card.size', size, male, nodes.fem[i])));
    var regs = nodes.regs[i].map(regionName);
    card.appendChild(make('p', null, regs.length ?
                          t('card.regions', regs.join(', '), nodes.regKnown[i], size) :
                          t('card.noRegions')));
    if (data.github) {
      card.appendChild(make('p', null, t('card.github', nodes.github[i], size)));
    }
    if (!vis.nodes[i]) {
      card.appendChild(make('p', 'muted', t('card.hidden')));
      return;
    }
    var links = [];
    eachVisibleLink(i, function (j, other) { links.push({j: j, other: other}); });
    links.sort(function (a, b) { return eventDate(a.other) - eventDate(b.other); });
    card.appendChild(make('h3', null, t('card.links', links.length)));
    var list = make('ul', 'links');
    links.slice(0, LINKS_MAX).forEach(function (link) {
      var other = link.other;
      var button = make('button');
      button.type = 'button';
      // the arrow shows the order of the teams in time
      button.appendChild(make('span', 'muted', data.edges.dst[link.j] === i ? '←' : '→'));
      button.appendChild(dot(data.origins[prep.origin[other]].color));
      var text = dateText(eventDate(other)) + ' · ' + tr(data.origins[prep.origin[other]].title) +
                 (data.names ? ' · ' + data.nodes.name[other] : '') +
                 ' · ' + t('card.shared', data.edges.w[link.j]);
      button.appendChild(make('span', null, text));
      button.addEventListener('click', function () { selectNode(other, true); });
      var li = make('li');
      li.appendChild(button);
      list.appendChild(li);
    });
    card.appendChild(list);
    if (links.length > LINKS_MAX) {
      card.appendChild(make('p', 'muted', t('card.more', links.length - LINKS_MAX)));
    }
  }

  function updateSearch() {
    var results = el('search-results');
    results.textContent = '';
    var q = el('search').value.trim().toLowerCase();
    if (!data.names || q.length < SEARCH_MIN) {
      return;
    }
    if (!lowerNames) {
      lowerNames = data.nodes.name.map(function (n) { return n.toLowerCase(); });
    }
    var found = 0;
    for (var i = 0; i < prep.n && found < SEARCH_MAX; i++) {
      if (!vis.nodes[i] || lowerNames[i].indexOf(q) < 0) {
        continue;
      }
      var button = make('button');
      button.type = 'button';
      button.appendChild(dot(data.origins[prep.origin[i]].color));
      button.appendChild(make('span', null, data.nodes.name[i]));
      button.appendChild(make('span', 'muted', dateText(eventDate(i))));
      button.addEventListener('click', selectNode.bind(null, i, true));
      var li = make('li');
      li.appendChild(button);
      results.appendChild(li);
      found++;
    }
    if (found === 0) {
      results.appendChild(make('li', 'muted', t('search.none')));
    }
  }

  // ---------------------------------------------------------------------------
  // Panels
  // ---------------------------------------------------------------------------

  function layerButton(origins, cls, title) {
    var b = make('button', cls);
    b.type = 'button';
    var teams = origins.reduce(function (sum, k) { return sum + prep.originNodes[k]; }, 0);
    b.title = t('layers.teams', title, teams);
    if (teams === 0) {
      b.classList.add('no-teams');
    }
    b.addEventListener('click', function () { toggleOrigins(origins); });
    layerButtons.push({button: b, origins: origins});
    return b;
  }

  // a hidden one shows all, otherwise all are hidden
  function toggleOrigins(origins) {
    var show = origins.some(function (k) { return state.hidden[k]; });
    origins.forEach(function (k) {
      if (show) {
        delete state.hidden[k];
      } else {
        state.hidden[k] = true;
      }
    });
    applyState(false);
  }

  function buildLayers() {
    var root = el('layers');
    var legend = data.legend;
    var all = data.origins.map(function (o, k) { return k; });
    var actions = make('div', 'layer-actions');
    var showAll = make('button', null, t('layers.all'));
    showAll.type = 'button';
    showAll.addEventListener('click', function () {
      state.hidden = {};
      applyState(false);
    });
    var hideAll = make('button', null, t('layers.none'));
    hideAll.type = 'button';
    hideAll.addEventListener('click', function () {
      all.forEach(function (k) { state.hidden[k] = true; });
      applyState(false);
    });
    actions.appendChild(showAll);
    actions.appendChild(hideAll);
    root.appendChild(actions);

    var cells = function (filter) {
      var origins = [];
      legend.seasons.forEach(function (season) {
        season.cells.forEach(function (k, col) {
          if (k !== null && filter(season, col)) {
            origins.push(k);
          }
        });
      });
      return origins;
    };
    var table = make('table', 'onti');
    var head = make('tr');
    var corner = make('th');
    corner.appendChild(layerButton(cells(function () { return true; }), 'season',
                                   tr(legend.ontiTitle)));
    corner.lastChild.textContent = tr(legend.ontiTitle);
    head.appendChild(corner);
    for (var c = 0; c < legend.columns.length;) {
      var span = 1;
      while (c + span < legend.columns.length &&
             tr(legend.columns[c + span][0]) === tr(legend.columns[c][0])) {
        span++;
      }
      var track = make('th', 'track', tr(legend.columns[c][0]));
      track.colSpan = span;
      head.appendChild(track);
      c += span;
    }
    table.appendChild(head);
    var stages = make('tr');
    stages.appendChild(make('th'));
    legend.columns.forEach(function (column, col) {
      var th = make('th');
      var b = layerButton(cells(function (s, k) { return k === col; }), 'stage',
                          tr(column[0]) + ', ' + tr(column[1]));
      b.textContent = tr(column[1]);
      th.appendChild(b);
      stages.appendChild(th);
    });
    table.appendChild(stages);
    legend.seasons.forEach(function (season) {
      var row = make('tr');
      var th = make('th', 'season');
      var b = layerButton(season.cells.filter(function (k) { return k !== null; }), 'season',
                          tr(legend.ontiTitle) + ' ' + season.season);
      b.textContent = season.season;
      th.appendChild(b);
      row.appendChild(th);
      season.cells.forEach(function (k) {
        var td = make('td');
        if (k === null) {
          td.appendChild(make('span', 'empty-cell', '·'));
        } else {
          var cell = layerButton([k], null, tr(data.origins[k].title));
          cell.appendChild(dot(data.origins[k].color));
          td.appendChild(cell);
        }
        row.appendChild(td);
      });
      table.appendChild(row);
    });
    root.appendChild(table);
    // seasons without finals yet, under the table to keep it narrow
    legend.seasons.filter(function (season) { return season.running; }).forEach(function (season) {
      root.appendChild(make('p', 'running', season.season + ' — ' + tr(legend.running)));
    });

    legend.groups.forEach(function (group) {
      var box = make('div', 'group');
      box.appendChild(make('h3', null, tr(group.title)));
      group.rows.forEach(function (row) {
        var line = make('div', 'group-row');
        row.items.forEach(function (item) {
          var chip = layerButton(item.origins, 'chip', tr(item.name));
          chip.appendChild(dot(row.color));
          chip.appendChild(make('span', null, tr(item.name)));
          line.appendChild(chip);
        });
        box.appendChild(line);
      });
      root.appendChild(box);
    });
  }

  function updateLayers() {
    layerButtons.forEach(function (lb) {
      var off = lb.origins.length > 0 && lb.origins.every(function (k) { return state.hidden[k]; });
      lb.button.classList.toggle('off', off);
      lb.button.setAttribute('aria-pressed', String(!off));
    });
  }

  function updateColorLegend() {
    var box = el('color-legend');
    box.textContent = '';
    if (state.scheme === 'events') {
      box.hidden = true;
      return;
    }
    box.hidden = false;
    var items;
    if (state.scheme === 'sex') {
      box.appendChild(make('h2', null, t('legend.sex')));
      items = data.colorLegends.sex.map(function (item) {
        return {color: item.color, label: item.share + '%'};
      }).concat([{color: data.colorLegends.sexUnknown.color, label: t('legend.sexUnknown')}]);
    } else {
      box.appendChild(make('h2', null, t('legend.reg')));
      items = data.colorLegends.reg.map(function (item) {
        return {color: item.color, label: t('legend.reg.' + item.key)};
      });
    }
    var row = make('div', 'legend-row');
    items.forEach(function (item) {
      var e = make('span', 'legend-item');
      e.appendChild(dot(item.color));
      e.appendChild(make('span', null, item.label));
      row.appendChild(e);
    });
    box.appendChild(row);
  }

  function regionName(code) {
    return regionNames[code] ? tr(regionNames[code]) : String(code);
  }

  // the texts of the current language: static elements, lists and the layers
  function buildTexts() {
    document.documentElement.lang = state.lang;
    document.title = t('title');
    Array.prototype.forEach.call(document.querySelectorAll('[data-i18n]'), function (e) {
      e.textContent = t(e.getAttribute('data-i18n'));
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-i18n-attr]'), function (e) {
      e.getAttribute('data-i18n-attr').split(';').forEach(function (pair) {
        var parts = pair.split(':');
        e.setAttribute(parts[0], t(parts[1]));
      });
    });

    var built = [t('built', data.built)];
    if (!data.names) {
      built.push(t('built.noNames'));
    }
    if (data.filterRegions.length > 0) {
      built.push(t('built.regions', data.filterRegions.map(regionName).join(', ')));
    }
    el('built').textContent = built.join(' · ');

    var region = el('region');
    region.textContent = '';
    region.appendChild(make('option', null,
                            t(data.filterRegions.length > 0 ? 'region.selected' : 'region.whole')));
    region.lastChild.value = '';
    data.regions.filter(function (r) { return prep.regionNodes[r.code]; })
      .sort(function (a, b) { return tr(a.name).localeCompare(tr(b.name), t('locale')); })
      .forEach(function (r) {
        // teams of the region graph, as its own layout shows them
        var v = prep.views[r.code];
        var teams = v && v.nodes.length > 0 ? v.nodes.length : prep.regionNodes[r.code];
        var option = make('option', null, tr(r.name) + ' (' + teams + ')');
        option.value = String(r.code);
        region.appendChild(option);
      });

    el('edge-single-label').textContent = data.teamSize === VERTEX_MIN_TEAM ?
      t('edges.single', fmt(edgeCounts.single)) :
      t('edges.singleRange', data.teamSize - 1, fmt(edgeCounts.single));
    el('edge-team-label').textContent = t('edges.team', data.teamSize,
                                          fmt(prep.m - edgeCounts.single));
    el('edge-selection-label').textContent = t('edges.selection', fmt(edgeCounts.selection));

    el('layers').textContent = '';
    layerButtons = [];
    buildLayers();
  }

  function buildControls() {
    Array.prototype.forEach.call(el('lang').querySelectorAll('button'), function (b) {
      b.addEventListener('click', function () {
        state.lang = b.getAttribute('data-lang');
        buildTexts();
        updateColorLegend();
        applyState(false);
      });
    });

    Array.prototype.forEach.call(el('scheme').querySelectorAll('button'), function (b) {
      b.addEventListener('click', function () {
        state.scheme = b.getAttribute('data-scheme');
        buildColors();
        updateColorLegend();
        applyState(false);
      });
    });

    var region = el('region');
    region.addEventListener('change', function () {
      state.region = region.value ? Number(region.value) : null;
      selected = -1;
      applyState(true);
    });
    el('own').addEventListener('change', function () {
      state.own = el('own').checked;
      applyState(true);
    });

    ['year-from', 'year-to'].forEach(function (id) {
      var select = el(id);
      for (var y = prep.minYear; y <= prep.maxYear; y++) {
        var option = make('option', null, String(y));
        option.value = String(y);
        select.appendChild(option);
      }
      select.addEventListener('change', function () {
        state.yearFrom = Number(el('year-from').value);
        state.yearTo = Number(el('year-to').value);
        if (state.yearFrom > state.yearTo) {
          if (id === 'year-from') {
            state.yearTo = state.yearFrom;
          } else {
            state.yearFrom = state.yearTo;
          }
        }
        applyState(false);
      });
    });

    [['edge-single', 'single'], ['edge-team', 'team'], ['edge-selection', 'selection'],
     ['isolated', 'isolated']].forEach(function (pair) {
      el(pair[0]).addEventListener('change', function () {
        state[pair[1]] = el(pair[0]).checked;
        applyState(false);
      });
    });

    if (!data.names) {
      el('search-section').hidden = true;
    }
    el('search').addEventListener('input', updateSearch);

    el('reset').addEventListener('click', function () {
      // the language is not a filter
      var lang = state.lang;
      state = M.defaultState(prep);
      state.lang = lang;
      selected = -1;
      el('search').value = '';
      buildColors();
      updateColorLegend();
      applyState(true);
    });

    el('png').addEventListener('click', function () {
      render();
      canvas.toBlob(function (blob) {
        var a = make('a');
        a.href = URL.createObjectURL(blob);
        a.download = PNG_NAME;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        setTimeout(function () { URL.revokeObjectURL(a.href); }, IDLE_REDRAW_MS);
      });
    });
  }

  function updateControls() {
    Array.prototype.forEach.call(el('lang').querySelectorAll('button'), function (b) {
      b.setAttribute('aria-pressed', String(b.getAttribute('data-lang') === state.lang));
    });
    Array.prototype.forEach.call(el('scheme').querySelectorAll('button'), function (b) {
      b.setAttribute('aria-pressed', String(b.getAttribute('data-scheme') === state.scheme));
    });
    el('region').value = state.region === null ? '' : String(state.region);
    var v = state.region !== null ? prep.views[state.region] : null;
    el('own').disabled = !v || v.nodes.length === 0;
    el('own').checked = state.own && !el('own').disabled;
    el('year-from').value = String(state.yearFrom);
    el('year-to').value = String(state.yearTo);
    el('edge-single').checked = state.single;
    el('edge-team').checked = state.team;
    el('edge-selection').checked = state.selection;
    el('isolated').checked = state.isolated;
  }

  function tiles(root, items) {
    root.textContent = '';
    items.forEach(function (item) {
      var tile = make('div', 'tile');
      tile.appendChild(make('div', 'label', item[0]));
      tile.appendChild(make('div', 'value', fmt(item[1])));
      root.appendChild(tile);
    });
  }

  // the summary of match-teams.py; "N: M" blocks become bars
  function renderLines(root, lines, none) {
    var dist = /^(\d+): (\d+)$/;
    root.textContent = '';
    for (var i = 0; i < lines.length; i++) {
      var line = lines[i];
      var next = i + 1 < lines.length ? lines[i + 1] : '';
      if (/:$/.test(line) && (dist.test(next) || next === none)) {
        root.appendChild(make('h4', null, line.slice(0, -1)));
        var rows = [];
        for (i++; i < lines.length && lines[i] !== ''; i++) {
          var m = dist.exec(lines[i]);
          if (m) {
            rows.push([m[1], Number(m[2])]);
          }
        }
        root.appendChild(rows.length ? bars(rows) : make('p', 'muted', none));
        continue;
      }
      if (line !== '') {
        root.appendChild(make('p', null, line));
      }
    }
  }

  function bars(rows) {
    var max = Math.max.apply(null, rows.map(function (r) { return r[1]; }));
    var box = make('div', 'bars');
    rows.forEach(function (r) {
      box.appendChild(make('span', 'key', r[0]));
      var track = make('span', 'track');
      track.title = r[0] + ': ' + fmt(r[1]);
      var bar = make('span', 'bar');
      bar.style.width = (max > 0 ? r[1] / max * BAR_SPAN : 0) + '%';
      track.appendChild(bar);
      track.appendChild(make('span', 'num', fmt(r[1])));
      box.appendChild(track);
    });
    return box;
  }

  function renderSummary() {
    var regionView = state.region !== null ? prep.views[state.region] : null;
    var summary = regionView ? regionView.summary : data.summary;
    var numbers = summary.tiles;
    var whole = t(data.filterRegions.length > 0 ? 'summary.selected' : 'summary.whole');
    el('summary-title').textContent = t('summary.of',
                                        state.region === null ? whole : regionName(state.region));
    var note = el('summary-note');
    note.hidden = state.region === null;
    var items = [];
    if (regionView) {
      // read_teams() counts the participants and the events over all data
      note.textContent = t('summary.regionNote');
    } else {
      items.push([t('tile.students'), numbers.students], [t('tile.events'), numbers.events]);
      note.textContent = t('summary.noRegion');
    }
    items.push([t('tile.teams'), numbers.teams], [t('tile.vertices'), numbers.vertices],
               [t('tile.edges'), numbers.edges], [t('tile.clusters'), numbers.clusters],
               [t('tile.giantVertices'), numbers.giantVertices],
               [t('tile.giantStudents'), numbers.giantStudents]);
    tiles(el('tiles'), items);
    renderLines(el('summary'), tr(summary.lines), tr(data.summaryNone));
  }

  function renderVisible() {
    var s = vis.stats;
    tiles(el('visible'), [[t('visible.teams'), s.vertices], [t('visible.links'), s.edges],
                          [t('tile.clusters'), s.clusters],
                          [t('tile.giantVertices'), s.giantVertices],
                          [t('visible.giantEdges'), s.giantEdges]]);
    var message = el('message');
    message.hidden = s.vertices > 0;
    message.textContent = t('noTeams');
  }

  // ---------------------------------------------------------------------------
  // State
  // ---------------------------------------------------------------------------

  function applyState(layoutChanged) {
    vis = M.visibility(data, prep, state);
    if (layoutChanged || !layout) {
      buildLayout();
      if (selected >= 0 && isNaN(layout.x[selected])) {
        selected = -1;
      }
    }
    updateControls();
    updateLayers();
    renderVisible();
    renderSummary();
    renderCard();
    updateSearch();
    if (layoutChanged && view.width > 0) {
      fit();
    }
    var hash = M.encodeState(data, prep, state);
    try {
      history.replaceState(null, '', hash ? '#' + hash : location.pathname + location.search);
    } catch (e) {
      // some browsers refuse the history of file:// pages
    }
    requestFrame(true);
  }

  window.addEventListener('hashchange', function () {
    state = M.decodeState(data, prep, location.hash.slice(1));
    buildTexts();
    buildColors();
    updateColorLegend();
    applyState(true);
  });

  buildControls();
  buildTexts();
  buildColors();
  updateColorLegend();
  applyState(true);
  resize();
  if (window.ResizeObserver) {
    new ResizeObserver(resize).observe(el('map'));
  } else {
    window.addEventListener('resize', resize);
  }
  if (document.fonts) {
    // the names drawn before the font was loaded
    document.fonts.ready.then(function () { requestFrame(true); });
  }
})();
