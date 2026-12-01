#!/usr/bin/python3
# ------------------------------------------------------------------------------
# Kruzhok Movement teams graph: the event colors legend
#
# Alexey Fedoseev <aleksey@fedoseev.net>, 2026
# ------------------------------------------------------------------------------

import importlib.util
import math
import re
import sys
try:
    import cairo
except ImportError:
    try:
        import cairocffi as cairo
    except ImportError:
        # build-dashboard.py uses the legend data only
        cairo = None

# ------------------------------------------------------------------------------
# Global constants
# ------------------------------------------------------------------------------

MATCH_TEAMS = 'match-teams.py'
RESULT_SVG = 'event-labels.svg'
RESULT_PNG = 'event-labels.png'
PNG_SCALE = 1

LEGEND_FONT = 'DejaVu Sans'
FONT_SIZE = 20
ROW_HEIGHT = 30
MARKER_RADIUS = 10
EMPTY_RADIUS = 2
MARGIN = 16
COLUMN_GAP = 24
TEXT_GAP = 10
SECTION_GAP = 24
RULE_WIDTH = 1
OUTLINE_WIDTH = 1

TEXT_COLOR = '#222222'
MUTED_COLOR = '#777777'
OUTLINE_COLOR = '#000000'

ONTI_TITLE = 'НТО'
ONTI_RUNNING = 'идёт'
OTHERS_TITLE = 'Другие мероприятия'
NAMES_SEPARATOR = ' · '

# ONTI origin key: track, season, stage
ONTI_KEY = re.compile(r'^ОНТИ(?:-(СТУД|ДЖУН))?-(\d{4}/\d\d)(?:\((2|Ф)\))?$')
ONTI_FINAL = 'Ф'

# grid columns: track title, stage title, (track, stage) keys
ONTI_COLUMNS = (
    ('Школьники', 'Этап 2', (('', '2'),)),
    ('Школьники', 'Финал', (('', ONTI_FINAL),)),
    ('Студтрек', 'Отбор', (('СТУД', ''), ('СТУД', '2'))),
    ('Студтрек', 'Финал', (('СТУД', ONTI_FINAL),)),
    ('Junior', 'Финал', (('ДЖУН', ONTI_FINAL),)),
)

# the other origins grouped by type
LEGEND_GROUPS = (
    ('hackathon', 'Хакатоны'),
    ('projects', 'Проекты'),
    ('contest', 'Конкурсы'),
)

LEGEND_NAMES = {
    'НКФП': 'НКФП',
    'ПБ': 'Практики будущего',
    'ОРЗ': 'Открываем Россию заново',
    'KRUZHOK.PRO': 'KRUZHOK.PRO',
    'FOSS': 'Open Source',
    'ВОСТОК': 'Восток',
    'ДЕЖУРНЫЙ': 'Дежурный по планете',
    'ТАЛАНТ-2035': 'Талант 20.35',
    'МОРРОБ': 'Морская робототехника',
    'УЧЕБУ': 'Ученые будущего',
    'AI-ACADEMY': 'AI-Academy',
    'ИТ-КЛАСС': 'ИТ-класс',
    'КОСМОС': 'Таланты для космоса',
    'ТЕХНОГТО': 'ТехноГТО',
    'РСВ': 'Россия — страна возможностей',
    'Rukami(отбор)': 'Rukami',
    'Rukami(финал)': 'Rukami'
}

# ------------------------------------------------------------------------------
# Legend data
# ------------------------------------------------------------------------------

def load_match_teams():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location('match_teams', MATCH_TEAMS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

# ONTI cells hold origin keys, group rows are [color, [[name, [origins]]]]
def legend_data(origins, colors):
    columns = {}
    for i, column in enumerate(ONTI_COLUMNS):
        for key in column[2]:
            columns[key] = i
    group_types = [g[0] for g in LEGEND_GROUPS]
    seasons = {}
    finals = set([])
    groups = {}
    for origin, info in origins.items():
        if not info['active']:
            continue
        assert origin in colors, 'no color for origin {}'.format(origin)
        color = colors[origin]
        m = ONTI_KEY.match(origin)
        if m:
            track, season, stage = m.group(1) or '', m.group(2), m.group(3) or ''
            assert (track, stage) in columns, 'no legend column for origin {}'.format(origin)
            col = columns[(track, stage)]
            if season not in seasons:
                seasons[season] = {}
            assert col not in seasons[season], 'double legend cell for origin {}'.format(origin)
            seasons[season][col] = origin
            if stage == ONTI_FINAL:
                finals.add(season)
            continue
        assert origin in LEGEND_NAMES, 'no legend name for origin {}'.format(origin)
        assert info['type'] in group_types, 'no legend group for origin {}'.format(origin)
        name = LEGEND_NAMES[origin]
        if info['type'] not in groups:
            groups[info['type']] = []
        rows = groups[info['type']]
        for row in rows:
            if row[0] == color:
                for item in row[1]:
                    if item[0] == name:
                        item[1].append(origin)
                        break
                else:
                    row[1].append([name, [origin]])
                break
        else:
            rows.append([color, [[name, [origin]]]])
    return seasons, finals, groups

# ------------------------------------------------------------------------------
# Drawing
# ------------------------------------------------------------------------------

def rgb(color):
    return tuple(int(color[i:i + 2], 16) / 255.0 for i in (1, 3, 5))

def set_font(ctx, bold):
    ctx.select_font_face(LEGEND_FONT, cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(FONT_SIZE)

def text_width(ctx, text, bold=False):
    set_font(ctx, bold)
    return ctx.text_extents(text)[4]

def draw_text(ctx, x, cy, text, color=TEXT_COLOR, bold=False, center=False):
    set_font(ctx, bold)
    ascent, descent = ctx.font_extents()[0:2]
    if center:
        x -= ctx.text_extents(text)[4] / 2
    ctx.set_source_rgb(*rgb(color))
    ctx.move_to(x, cy + (ascent - descent) / 2)
    ctx.show_text(text)

def draw_marker(ctx, cx, cy, color):
    # drop the current point left by show_text, or arc joins it
    ctx.new_path()
    if color is None:
        ctx.arc(cx, cy, EMPTY_RADIUS, 0, 2 * math.pi)
        ctx.set_source_rgb(*rgb(MUTED_COLOR))
        ctx.fill()
        return
    ctx.arc(cx, cy, MARKER_RADIUS, 0, 2 * math.pi)
    ctx.set_source_rgb(*rgb(color))
    ctx.fill_preserve()
    ctx.set_source_rgb(*rgb(OUTLINE_COLOR))
    ctx.set_line_width(OUTLINE_WIDTH)
    ctx.stroke()

def draw_rule(ctx, x1, x2, y):
    ctx.set_source_rgb(*rgb(MUTED_COLOR))
    ctx.set_line_width(RULE_WIDTH)
    ctx.move_to(x1, y)
    ctx.line_to(x2, y)
    ctx.stroke()

def draw_onti(ctx, y, seasons, finals, colors):
    cy = y + ROW_HEIGHT / 2
    draw_text(ctx, 0, cy, ONTI_TITLE, bold=True)
    # column centers
    x = max(text_width(ctx, s) for s in seasons) + COLUMN_GAP
    centers = []
    for column in ONTI_COLUMNS:
        w = max(text_width(ctx, column[1]), 2 * MARKER_RADIUS)
        centers.append(x + w / 2)
        x += w + COLUMN_GAP
    # track titles over their columns
    first = 0
    for i in range(1, len(ONTI_COLUMNS) + 1):
        if i == len(ONTI_COLUMNS) or ONTI_COLUMNS[i][0] != ONTI_COLUMNS[first][0]:
            x1 = centers[first] - text_width(ctx, ONTI_COLUMNS[first][1]) / 2
            x2 = centers[i - 1] + text_width(ctx, ONTI_COLUMNS[i - 1][1]) / 2
            draw_text(ctx, (x1 + x2) / 2, cy, ONTI_COLUMNS[first][0], center=True)
            draw_rule(ctx, x1, x2, y + ROW_HEIGHT)
            first = i
    cy += ROW_HEIGHT
    for i, column in enumerate(ONTI_COLUMNS):
        draw_text(ctx, centers[i], cy, column[1], MUTED_COLOR, center=True)
    for season in sorted(seasons):
        cy += ROW_HEIGHT
        draw_text(ctx, 0, cy, season)
        for i in range(len(ONTI_COLUMNS)):
            origin = seasons[season].get(i)
            draw_marker(ctx, centers[i], cy, colors[origin] if origin else None)
        if season not in finals:
            draw_text(ctx, x, cy, ONTI_RUNNING, MUTED_COLOR)
    return cy + ROW_HEIGHT / 2

def draw_others(ctx, y, groups):
    cy = y + ROW_HEIGHT / 2
    draw_text(ctx, 0, cy, OTHERS_TITLE, bold=True)
    cx = max(text_width(ctx, g[1]) for g in LEGEND_GROUPS) + COLUMN_GAP + MARKER_RADIUS
    for typ, title in LEGEND_GROUPS:
        for i, row in enumerate(groups.get(typ, [])):
            cy += ROW_HEIGHT
            if i == 0:
                draw_text(ctx, 0, cy, title, MUTED_COLOR)
            draw_marker(ctx, cx, cy, row[0])
            draw_text(ctx, cx + MARKER_RADIUS + TEXT_GAP, cy,
                      NAMES_SEPARATOR.join(item[0] for item in row[1]))
    return cy + ROW_HEIGHT / 2

def draw_legend(ctx, data, colors):
    seasons, finals, groups = data
    y = draw_onti(ctx, 0, seasons, finals, colors)
    draw_others(ctx, y + SECTION_GAP, groups)

def save_legend(data, colors):
    assert cairo, 'pycairo or cairocffi is required to draw the legend'
    rec = cairo.RecordingSurface(cairo.CONTENT_COLOR_ALPHA, None)
    draw_legend(cairo.Context(rec), data, colors)
    x0, y0, w, h = rec.ink_extents()
    width = int(math.ceil(w)) + 2 * MARGIN
    height = int(math.ceil(h)) + 2 * MARGIN

    svg = cairo.SVGSurface(RESULT_SVG, width, height)
    ctx = cairo.Context(svg)
    ctx.translate(MARGIN - x0, MARGIN - y0)
    draw_legend(ctx, data, colors)
    svg.finish()

    png = cairo.ImageSurface(cairo.FORMAT_ARGB32, width * PNG_SCALE, height * PNG_SCALE)
    ctx = cairo.Context(png)
    ctx.scale(PNG_SCALE, PNG_SCALE)
    ctx.translate(MARGIN - x0, MARGIN - y0)
    draw_legend(ctx, data, colors)
    png.write_to_png(RESULT_PNG)
    print('saved {} and {} ({}x{})'.format(RESULT_SVG, RESULT_PNG, width, height))

if __name__ == '__main__':
    mt = load_match_teams()
    colors = mt.read_colors(mt.COLORS_FILE)
    save_legend(legend_data(mt.TeamOrigins, colors), colors)
