// -----------------------------------------------------------------------------
// Kruzhok Movement teams graph: the dashboard model (filters, clusters, URL)
//
// Alexey Fedoseev <aleksey@fedoseev.net>, 2026
// -----------------------------------------------------------------------------

'use strict';

var KruzhokModel = (function () {

  var DAY_MS = 86400000;
  var SCHEMES = ['events', 'sex', 'reg'];
  var EDGES_ALL = '111';

  // per-node and per-origin lookups of the data
  function prepare(data) {
    var n = data.nodes.event.length;
    var origin = new Int32Array(n);
    var year = new Int32Array(n);
    var minYear = Infinity;
    var maxYear = -Infinity;
    var originNodes = new Int32Array(data.origins.length);
    var regionNodes = {};
    for (var i = 0; i < n; i++) {
      var e = data.nodes.event[i];
      origin[i] = data.events.origin[e];
      year[i] = new Date(data.events.date[e] * DAY_MS).getUTCFullYear();
      minYear = Math.min(minYear, year[i]);
      maxYear = Math.max(maxYear, year[i]);
      originNodes[origin[i]]++;
      data.nodes.regs[i].forEach(function (code) {
        regionNodes[code] = (regionNodes[code] || 0) + 1;
      });
    }
    var views = {};
    data.views.forEach(function (v) { views[v.region] = v; });
    var keyIndex = {};
    data.origins.forEach(function (o, k) { keyIndex[o.key] = k; });
    return {n: n, m: data.edges.src.length, origin: origin, year: year,
            languages: data.languages,
            minYear: minYear, maxYear: maxYear, originNodes: originNodes,
            regionNodes: regionNodes, views: views, keyIndex: keyIndex,
            teamSize: data.teamSize};
  }

  function defaultState(prep) {
    return {lang: prep.languages[0], scheme: 'events', hidden: {}, single: true, team: true,
            selection: true, yearFrom: prep.minYear, yearTo: prep.maxYear, region: null,
            own: true, isolated: false};
  }

  // the region layout in use, or null for the whole graph
  function activeView(prep, state) {
    if (state.region === null || !state.own) {
      return null;
    }
    var view = prep.views[state.region];
    return view && view.nodes.length > 0 ? view : null;
  }

  function visibility(data, prep, state) {
    var nodes = data.nodes;
    var edges = data.edges;
    var view = activeView(prep, state);
    var inView = null;
    if (view) {
      inView = new Uint8Array(prep.n);
      view.nodes.forEach(function (v) { inView[v] = 1; });
    }
    var nodeOn = new Uint8Array(prep.n);
    for (var i = 0; i < prep.n; i++) {
      if (state.hidden[prep.origin[i]] || prep.year[i] < state.yearFrom ||
          prep.year[i] > state.yearTo) {
        continue;
      }
      // a region keeps the teams with a member from it (FILTER_REGIONS)
      if (state.region !== null &&
          (inView ? !inView[i] : nodes.regs[i].indexOf(state.region) < 0)) {
        continue;
      }
      nodeOn[i] = 1;
    }
    var edgeOn = new Uint8Array(prep.m);
    var degree = new Int32Array(prep.n);
    for (var j = 0; j < prep.m; j++) {
      var a = edges.src[j];
      var b = edges.dst[j];
      if (!nodeOn[a] || !nodeOn[b]) {
        continue;
      }
      // off single = FULL_GRAPH False, off selection = SKIP_SELECTION True
      if (edges.w[j] >= prep.teamSize ? !state.team : !state.single) {
        continue;
      }
      if (edges.sel[j] && !state.selection) {
        continue;
      }
      edgeOn[j] = 1;
      degree[a]++;
      degree[b]++;
    }
    if (!state.isolated) {
      // the graph has only linked teams
      for (i = 0; i < prep.n; i++) {
        if (nodeOn[i] && degree[i] === 0) {
          nodeOn[i] = 0;
        }
      }
    }
    return {nodes: nodeOn, edges: edgeOn, degree: degree, view: view,
            stats: components(data, prep, nodeOn, edgeOn)};
  }

  // weak components; the giant is the first largest one, as igraph picks it
  function components(data, prep, nodeOn, edgeOn) {
    var parent = new Int32Array(prep.n);
    for (var i = 0; i < prep.n; i++) {
      parent[i] = i;
    }
    function find(v) {
      while (parent[v] !== v) {
        parent[v] = parent[parent[v]];
        v = parent[v];
      }
      return v;
    }
    var edgesOn = 0;
    for (var j = 0; j < prep.m; j++) {
      if (!edgeOn[j]) {
        continue;
      }
      edgesOn++;
      var ra = find(data.edges.src[j]);
      var rb = find(data.edges.dst[j]);
      if (ra !== rb) {
        parent[Math.max(ra, rb)] = Math.min(ra, rb);
      }
    }
    var size = new Int32Array(prep.n);
    var vertices = 0;
    var clusters = 0;
    for (i = 0; i < prep.n; i++) {
      if (nodeOn[i]) {
        vertices++;
        var r = find(i);
        if (size[r] === 0) {
          clusters++;
        }
        size[r]++;
      }
    }
    var giant = -1;
    for (i = 0; i < prep.n; i++) {
      if (nodeOn[i] && (giant < 0 || size[find(i)] > size[giant])) {
        giant = find(i);
      }
    }
    var giantEdges = 0;
    if (giant >= 0) {
      for (j = 0; j < prep.m; j++) {
        if (edgeOn[j] && find(data.edges.src[j]) === giant) {
          giantEdges++;
        }
      }
    }
    return {vertices: vertices, edges: edgesOn, clusters: clusters,
            giantVertices: giant >= 0 ? size[giant] : 0, giantEdges: giantEdges,
            giant: giant, find: find};
  }

  // the view state in the URL hash: language, scheme, origins, edges, years, region
  function encodeState(data, prep, state) {
    var parts = [];
    if (state.lang !== prep.languages[0]) {
      parts.push('lang=' + state.lang);
    }
    if (state.scheme !== SCHEMES[0]) {
      parts.push('scheme=' + state.scheme);
    }
    // the shorter list: hidden or shown origins
    var hidden = [];
    var shown = [];
    data.origins.forEach(function (o, k) {
      (state.hidden[k] ? hidden : shown).push(encodeURIComponent(o.key));
    });
    if (hidden.length > 0) {
      parts.push(shown.length < hidden.length ? 'show=' + shown.join(',') : 'hide=' + hidden.join(','));
    }
    var edges = [state.single, state.team, state.selection].map(Number).join('');
    if (edges !== EDGES_ALL) {
      parts.push('edges=' + edges);
    }
    if (state.yearFrom !== prep.minYear || state.yearTo !== prep.maxYear) {
      parts.push('years=' + state.yearFrom + '-' + state.yearTo);
    }
    if (state.region !== null) {
      parts.push('region=' + state.region);
      if (!state.own) {
        parts.push('own=0');
      }
    }
    if (state.isolated) {
      parts.push('isolated=1');
    }
    return parts.join('&');
  }

  function decodeState(data, prep, hash) {
    var state = defaultState(prep);
    (hash || '').split('&').forEach(function (part) {
      var eq = part.indexOf('=');
      if (eq < 0) {
        return;
      }
      var name = part.slice(0, eq);
      var value = part.slice(eq + 1);
      if (name === 'lang' && prep.languages.indexOf(value) >= 0) {
        state.lang = value;
      } else if (name === 'scheme' && SCHEMES.indexOf(value) >= 0) {
        state.scheme = value;
      } else if (name === 'hide' || name === 'show') {
        var listed = {};
        value.split(',').forEach(function (key) {
          try {
            var k = prep.keyIndex[decodeURIComponent(key)];
            if (k !== undefined) {
              listed[k] = true;
            }
          } catch (e) {
            // a broken key is skipped
          }
        });
        data.origins.forEach(function (o, k) {
          if (name === 'hide' ? listed[k] : !listed[k]) {
            state.hidden[k] = true;
          }
        });
      } else if (name === 'edges' && /^[01]{3}$/.test(value)) {
        state.single = value[0] === '1';
        state.team = value[1] === '1';
        state.selection = value[2] === '1';
      } else if (name === 'years') {
        var m = /^(\d+)-(\d+)$/.exec(value);
        if (m) {
          state.yearFrom = Math.max(prep.minYear, Math.min(prep.maxYear, Number(m[1])));
          state.yearTo = Math.max(state.yearFrom, Math.min(prep.maxYear, Number(m[2])));
        }
      } else if (name === 'region' && /^\d+$/.test(value) && prep.regionNodes[Number(value)]) {
        state.region = Number(value);
      } else if (name === 'own') {
        state.own = value !== '0';
      } else if (name === 'isolated') {
        state.isolated = value === '1';
      }
    });
    return state;
  }

  return {prepare: prepare, defaultState: defaultState, activeView: activeView,
          visibility: visibility, components: components,
          encodeState: encodeState, decodeState: decodeState};
})();

if (typeof module !== 'undefined') {
  module.exports = KruzhokModel;
}
