#!/usr/bin/python3
# ------------------------------------------------------------------------------
# Kruzhok Movement teams graph: the static dashboard builder
#
# Alexey Fedoseev <aleksey@fedoseev.net>, 2026
# ------------------------------------------------------------------------------

import csv
import datetime
import hashlib
import importlib.util
import json
import os
import random
import shutil
import sys
import time

# ------------------------------------------------------------------------------
# Global constants and flags
# ------------------------------------------------------------------------------

TEAM_NAMES = True        # False for a public copy
REGION_LAYOUTS = True    # summary and own layout of each region
FILTER_REGIONS = []      # build from these regions only (empty: all)

MAKE_LEGEND = 'make-legend.py'
SOURCE_DIR = 'dashboard'
SOURCE_FILES = ('index.html', 'dashboard.css', 'dashboard-i18n.js', 'dashboard-model.js',
                'dashboard.js', 'fonts/BloggerSans-Medium.ttf', 'fonts/Inter-cyrillic.woff2',
                'fonts/Inter-latin.woff2', 'fonts/LICENSE.txt')
OUTPUT_DIR = 'www'
DATA_FILE = 'data.js'
DATA_VARIABLE = 'KRUZHOK_DATA'
REGION_CODES_FILE = 'region-codes.csv'
REGION_NAME = {'ru': 'Регион {}', 'en': 'Region {}'}
LANGUAGES = ('ru', 'en')                     # the first is the default and the source
TRANSLATIONS_FILE = 'translations-{}.csv'    # in SOURCE_DIR: Russian text:translation

LAYOUT_CACHE = 'dashboard-layout.csv'
LAYOUT_GRID = 'nogrid'   # as plot_graph(); 'grid' is much faster for big graphs
LAYOUT_SEED = 1
LAYOUT_MARGIN = 15       # as plot_graph()
LAYOUT_KEY_LENGTH = 16
LAYOUT_DIGITS = 6
LAYOUT_EDGES_KEY = 'edges'
WHOLE_SCOPE = 0          # layout cache scope of the whole graph, regions use codes
COORD_DIGITS = 1

SEX_STEPS = 10
REGION_LEGEND = ((0, 'none'), (2, 'one'), (3, 'many'))   # category, label key of the page

# ------------------------------------------------------------------------------
# Modules
# ------------------------------------------------------------------------------

def log(*s):
    print(*s)
    sys.stdout.flush()

def load_modules():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location('make_legend', MAKE_LEGEND)
    ml = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ml)
    mt = ml.load_match_teams()
    # the full graph: the dashboard filters it
    mt.DEBUG = False
    mt.BUILD_GRAPH = True
    mt.FULL_GRAPH = True
    mt.CALCULATE_CLUSTERS = True
    mt.SKIP_SELECTION = False
    mt.PLOT_LABELS = False
    mt.SAVE_CSV = False
    mt.USE_TOPICS = False
    mt.COLOR_SCHEME = 'events'
    mt.FILTER_TYPE = None
    mt.FILTER_ORIGIN = None
    mt.FILTER_PARTICIPANT = None
    return ml, mt

def read_region_codes(fname):
    codes = {}
    reader = csv.reader(open(fname, encoding='utf-8'), delimiter=':')
    for row in reader:
        if len(row) == 4:
            codes[int(row[0])] = row[1]
    return codes

class Texts:
    # a Russian text in all languages
    def __init__(self):
        self.tables = {}
        for lang in LANGUAGES[1:]:
            fname = os.path.join(SOURCE_DIR, TRANSLATIONS_FILE.format(lang))
            reader = csv.reader(open(fname, encoding='utf-8'), delimiter=':')
            self.tables[lang] = dict(row for row in reader if len(row) == 2)

    def get(self, text, required=True):
        result = {LANGUAGES[0]: text}
        for lang, table in self.tables.items():
            if text not in table:
                assert not required, 'no {} translation for "{}" in {}'.format(
                    lang, text, TRANSLATIONS_FILE.format(lang))
                log('no {} translation for "{}"'.format(lang, text))
            result[lang] = table.get(text, text)
        return result

# ------------------------------------------------------------------------------
# Graph runs
# ------------------------------------------------------------------------------

def run_graph(mt, inputs, regions):
    r, g, s, c, a = inputs
    mt.FILTER_REGIONS = regions
    mt.summary.clear()
    teams, teaminfo, emails, event_topics = mt.read_teams(r, g, s, c)
    if len(teams) == 0:
        return None
    graph, _ = mt.build_graph(teams, teaminfo, emails, r, event_topics, a)
    return {'teams': teams, 'teaminfo': teaminfo, 'emails': emails, 'graph': graph,
            'summary': summary_data(mt)}

def summary_data(mt):
    s = mt.summary
    graph = s.get('graph', (0, 0))
    clusters = s.get('clusters', (0, 0, 0, 0))
    return {'lines': dict((lang, mt.summary_lines(lang)) for lang in LANGUAGES),
            'tiles': {'students': s['students'], 'teams': s['teams'], 'events': s['events'],
                      'vertices': graph[0], 'edges': graph[1], 'clusters': clusters[0],
                      'giantVertices': clusters[1], 'giantEdges': clusters[2],
                      'giantStudents': clusters[3]}}

# ------------------------------------------------------------------------------
# Layout
# ------------------------------------------------------------------------------

def team_key(mt, ti):
    # a stable cache key without the team name
    text = '\t'.join((ti[mt.TI_ORIGIN], ti[mt.TI_EVENT], ti[mt.TI_TEAM]))
    return hashlib.sha256(text.encode('utf-8')).hexdigest()[0:LAYOUT_KEY_LENGTH]

def read_layout_cache(fname):
    cache = {}
    if not os.path.exists(fname):
        return cache
    reader = csv.reader(open(fname, encoding='utf-8'), delimiter=':')
    for row in reader:
        if len(row) == 3 and row[1] == LAYOUT_EDGES_KEY:
            cache.setdefault(int(row[0]), {})[LAYOUT_EDGES_KEY] = row[2]
        elif len(row) == 4:
            cache.setdefault(int(row[0]), {})[row[1]] = (float(row[2]), float(row[3]))
    return cache

def save_layout_cache(fname, cache):
    with open(fname, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f, delimiter=':')
        for scope in sorted(cache):
            for key, value in cache[scope].items():
                if key == LAYOUT_EDGES_KEY:
                    writer.writerow([scope, key, value])
                else:
                    writer.writerow([scope, key, round(value[0], LAYOUT_DIGITS),
                                     round(value[1], LAYOUT_DIGITS)])

def edges_signature(g, keys):
    pairs = sorted('{}>{}'.format(keys[a], keys[b]) for a, b in g.get_edgelist())
    return hashlib.sha256(','.join(pairs).encode('utf-8')).hexdigest()

def layout_graph(g, keys, cache, scope):
    random.seed(LAYOUT_SEED)
    cached = cache.get(scope, {})
    signature = edges_signature(g, keys)
    seed = [cached.get(k) for k in keys]
    missing = [v for v, p in enumerate(seed) if p is None]
    if not missing and cached.get(LAYOUT_EDGES_KEY) == signature:
        coords = [list(p) for p in seed]
    else:
        known = [p for p in seed if p is not None]
        if known:
            # new teams start next to their placed neighbours
            xs = [p[0] for p in known]
            ys = [p[1] for p in known]
            for v in missing:
                placed = [seed[n] for n in g.neighbors(v) if seed[n] is not None]
                if placed:
                    seed[v] = (sum(p[0] for p in placed) / len(placed) + random.random() - 0.5,
                               sum(p[1] for p in placed) / len(placed) + random.random() - 0.5)
                else:
                    seed[v] = (random.uniform(min(xs), max(xs)), random.uniform(min(ys), max(ys)))
            layout = g.layout_fruchterman_reingold(grid=LAYOUT_GRID, seed=[list(p) for p in seed])
        else:
            layout = g.layout_fruchterman_reingold(grid=LAYOUT_GRID)
        coords = [list(c) for c in layout.coords]
    cache[scope] = dict(zip(keys, [tuple(c) for c in coords]))
    cache[scope][LAYOUT_EDGES_KEY] = signature
    return coords

def fit_layout(coords, picture):
    # keep the aspect ratio, center in the picture
    xs = [c[0] for c in coords]
    ys = [c[1] for c in coords]
    width = max(xs) - min(xs)
    height = max(ys) - min(ys)
    span = max(width, height) or 1.0
    scale = (picture - 2 * LAYOUT_MARGIN) / span
    x0 = (picture - width * scale) / 2 - min(xs) * scale
    y0 = (picture - height * scale) / 2 - min(ys) * scale
    return ([round(x0 + x * scale, COORD_DIGITS) for x in xs],
            [round(y0 + y * scale, COORD_DIGITS) for y in ys])

# ------------------------------------------------------------------------------
# Data
# ------------------------------------------------------------------------------

def origin_title(ml, origin, texts):
    m = ml.ONTI_KEY.match(origin)
    if m:
        track, season, stage = m.group(1) or '', m.group(2), m.group(3) or ''
        for title, stage_title, keys in ml.ONTI_COLUMNS:
            if (track, stage) in keys:
                onti = texts.get(ml.ONTI_TITLE)
                title = texts.get(title)
                stage_title = texts.get(stage_title)
                return dict((lang, '{} {}: {}, {}'.format(onti[lang], season, title[lang],
                                                          stage_title[lang].lower()))
                            for lang in LANGUAGES)
    return texts.get(ml.LEGEND_NAMES[origin])

def origins_data(ml, mt, colors, texts):
    origins = []
    index = {}
    for origin, info in mt.TeamOrigins.items():
        if not info['active']:
            continue
        index[origin] = len(origins)
        origins.append({'key': origin, 'title': origin_title(ml, origin, texts),
                        'color': colors[origin], 'type': info['type']})
    seasons, finals, groups = ml.legend_data(mt.TeamOrigins, colors)
    legend = {
        'ontiTitle': texts.get(ml.ONTI_TITLE),
        'running': texts.get(ml.ONTI_RUNNING),
        'columns': [[texts.get(c[0]), texts.get(c[1])] for c in ml.ONTI_COLUMNS],
        'seasons': [{'season': season,
                     'cells': [index.get(seasons[season].get(i)) for i in range(len(ml.ONTI_COLUMNS))],
                     'running': season not in finals}
                    for season in sorted(seasons)],
        'othersTitle': texts.get(ml.OTHERS_TITLE),
        'groups': [{'title': texts.get(title),
                    'rows': [{'color': row[0],
                              'items': [{'name': texts.get(item[0]),
                                         'origins': [index[o] for o in item[1]]}
                                        for item in row[1]]}
                             for row in groups[typ]]}
                   for typ, title in ml.LEGEND_GROUPS if typ in groups]
    }
    return origins, index, legend

class Palette:
    def __init__(self):
        self.colors = []
        self.index = {}
    def add(self, color):
        if color not in self.index:
            self.index[color] = len(self.colors)
            self.colors.append(color)
        return self.index[color]

def color_legends(mt):
    ti = [None] * (mt.TI_WITH_REG + 1)
    sex = []
    for fem in range(SEX_STEPS + 1):
        ti[mt.TI_FEMALE] = fem
        ti[mt.TI_SEX] = SEX_STEPS
        sex.append({'color': mt.get_sex_color(ti), 'share': fem * 100 // SEX_STEPS})
    ti[mt.TI_SEX] = 0
    unknown = {'color': mt.get_sex_color(ti)}
    reg = []
    for cat, key in REGION_LEGEND:
        ti[mt.TI_REGIONS] = cat
        reg.append({'color': mt.get_reg_color(ti), 'key': key})
    return {'sex': sex, 'sexUnknown': unknown, 'reg': reg}

def date_days(date):
    return (date - datetime.date(1970, 1, 1)).days

def graph_data(mt, run, origin_index, inputs):
    regions, githubs = inputs[0], inputs[1]
    g = run['graph']
    teams = run['teams']
    teaminfo = run['teaminfo']
    emails = run['emails']
    team_hashes = g.vs['team'] if g.vcount() > 0 else []

    events = {}
    for t in team_hashes:
        ti = teaminfo[t]
        events[(ti[mt.TI_ORIGIN], ti[mt.TI_EVENT])] = mt.team_date(ti)
    event_list = sorted(events, key=lambda e: (events[e], origin_index[e[0]], e[1]))
    event_index = dict((e, i) for i, e in enumerate(event_list))

    sex_palette = Palette()
    reg_palette = Palette()
    nodes = {'event': [], 'size': [], 'fem': [], 'sexKnown': [], 'github': [],
             'regKnown': [], 'regs': [], 'sexColor': [], 'regColor': []}
    if TEAM_NAMES:
        nodes['name'] = []
    for t in team_hashes:
        ti = teaminfo[t]
        members = teams[t]
        member_regions = [regions[emails[h]] for h in members if emails[h] in regions]
        nodes['event'].append(event_index[(ti[mt.TI_ORIGIN], ti[mt.TI_EVENT])])
        nodes['size'].append(len(members))
        nodes['fem'].append(ti[mt.TI_FEMALE])
        nodes['sexKnown'].append(ti[mt.TI_SEX])
        nodes['github'].append(sum(1 for h in members if h in githubs))
        nodes['regKnown'].append(len(member_regions))
        nodes['regs'].append(sorted(set(member_regions)))
        nodes['sexColor'].append(sex_palette.add(mt.get_sex_color(ti)))
        nodes['regColor'].append(reg_palette.add(mt.get_reg_color(ti)))
        if TEAM_NAMES:
            nodes['name'].append(ti[mt.TI_TEAM])

    edge_list = g.get_edgelist() if g.vcount() > 0 else []
    edges = {'src': [e[0] for e in edge_list], 'dst': [e[1] for e in edge_list],
             'w': g.es['weight'] if edge_list else [],
             'sel': [int(mt.selection_pair(teaminfo[team_hashes[a]], teaminfo[team_hashes[b]]))
                     for a, b in edge_list]}
    return {'events': {'origin': [origin_index[e[0]] for e in event_list],
                       'name': [e[1] for e in event_list],
                       'date': [date_days(events[e]) for e in event_list]},
            'nodes': nodes, 'edges': edges,
            'palettes': {'sex': sex_palette.colors, 'reg': reg_palette.colors}}

# ------------------------------------------------------------------------------
# Build
# ------------------------------------------------------------------------------

def build():
    started = time.time()
    ml, mt = load_modules()
    log('reading data...')
    mt.init_teams()
    inputs = mt.read_inputs()
    colors = inputs[3]
    region_codes = read_region_codes(os.path.join(mt.DATADIR, REGION_CODES_FILE))
    texts = Texts()
    for lang in LANGUAGES:
        assert lang in mt.SUMMARY_TEXTS, 'no summary texts for {}'.format(lang)
    origins, origin_index, legend = origins_data(ml, mt, colors, texts)
    cache = read_layout_cache(LAYOUT_CACHE)

    log('whole graph...')
    whole = run_graph(mt, inputs, FILTER_REGIONS)
    assert whole is not None and whole['graph'].vcount() > 0, 'no teams to show'
    g = whole['graph']
    log('teams {}, graph: v {} e {}'.format(len(whole['teams']), g.vcount(), g.ecount()))
    data = graph_data(mt, whole, origin_index, inputs)
    keys = [team_key(mt, whole['teaminfo'][t]) for t in g.vs['team']]
    log('layout...')
    data['nodes']['x'], data['nodes']['y'] = fit_layout(layout_graph(g, keys, cache, WHOLE_SCOPE),
                                                        mt.PICTURE_SIZE)
    node_index = dict((t, i) for i, t in enumerate(g.vs['team']))

    codes = set(FILTER_REGIONS or region_codes)
    for regs in data['nodes']['regs']:
        if not FILTER_REGIONS:
            codes.update(regs)
    regions = []
    views = []
    for code in sorted(codes):
        if code in region_codes:
            name = texts.get(region_codes[code], required=False)
        else:
            name = dict((lang, REGION_NAME[lang].format(code)) for lang in LANGUAGES)
        region = {'code': code, 'name': name, 'teams': 0}
        regions.append(region)
        if not REGION_LAYOUTS:
            continue
        run = run_graph(mt, inputs, [code])
        if run is None:
            continue
        rg = run['graph']
        region['teams'] = len(run['teams'])
        log('region {} {}: teams {}, graph: v {} e {}'.format(
            code, name[LANGUAGES[0]], len(run['teams']), rg.vcount(), rg.ecount()))
        view = {'region': code, 'nodes': [], 'x': [], 'y': [],
                'picture': mt.region_picture_size(len(run['teams'])),
                'summary': run['summary']}
        if rg.vcount() > 0:
            for t in rg.vs['team']:
                assert t in node_index, 'region team out of the whole graph'
                view['nodes'].append(node_index[t])
            rkeys = [team_key(mt, run['teaminfo'][t]) for t in rg.vs['team']]
            view['x'], view['y'] = fit_layout(layout_graph(rg, rkeys, cache, code), view['picture'])
        views.append(view)

    data.update({
        'built': datetime.date.today().isoformat(),
        'languages': list(LANGUAGES),
        'summaryNone': dict((lang, mt.SUMMARY_TEXTS[lang]['none']) for lang in LANGUAGES),
        'names': TEAM_NAMES,
        'github': mt.USE_GITHUB,
        'teamSize': mt.TEAM_SIZE,
        'nameLimit': mt.TEAM_NAME_LIMIT,
        'picture': mt.PICTURE_SIZE,
        'filterRegions': FILTER_REGIONS,
        'origins': origins,
        'legend': legend,
        'colorLegends': color_legends(mt),
        'regions': regions,
        'summary': whole['summary'],
        'views': views
    })

    save_layout_cache(LAYOUT_CACHE, cache)
    for fname in SOURCE_FILES:
        target = os.path.join(OUTPUT_DIR, fname)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(os.path.join(SOURCE_DIR, fname), target)
    target = os.path.join(OUTPUT_DIR, DATA_FILE)
    with open(target + '.tmp', 'w', encoding='utf-8') as f:
        f.write('var {} = '.format(DATA_VARIABLE))
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
        f.write(';\n')
    os.replace(target + '.tmp', target)
    log('saved {} ({} KB) in {:.0f} s'.format(target, os.path.getsize(target) // 1024,
                                             time.time() - started))

if __name__ == '__main__':
    build()
