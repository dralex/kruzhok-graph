#!/usr/bin/python3
# ------------------------------------------------------------------------------
# Kruzhok Movement teams matching tool
#
# Alexey Fedoseev <aleksey@fedoseev.net>, 2020-2026
# ------------------------------------------------------------------------------

import csv
import igraph
import datetime
from os.path import join
import re
import random

# ------------------------------------------------------------------------------
# Global constants and flags
# ------------------------------------------------------------------------------

DEBUG = True
TEAM_SIZE = 2
USE_GITHUB = True
BUILD_GRAPH = True
CALCULATE_CLUSTERS = True
PLOT_GRAPH = False
FULL_GRAPH = True
SKIP_SELECTION = False
PLOT_LABELS = False
LABELS_COLOR = '#00000088'
EDGES_COLOR = '#00000088'
USE_TOPICS = False
SAVE_CSV = False
PRINT_SUMMARY = True
SUMMARY_LANG = 'ru' # 'ru' 'en'
COLOR_SCHEME = 'events' # 'events' 'sex' 'reg'
SAVE_SVG = True
SAVE_PNG = True
PICTURE_SIZE = 4000 #4000
# region graph pictures: (max teams, size), None for the rest
REGION_PICTURE_SIZES = ((10, 500), (50, 1000), (None, 2000))
FILTER_TYPE = None #['hackathon'] #['onti'] 
FILTER_ORIGIN = None #['ВОСТОК'] #, 'Rukami(отбор)', 'Rukami(финал)']
FILTER_PARTICIPANT = None
FILTER_REGIONS = []
ALL_REGIONS = False

RESULT_CSV = 'result.csv'
RESULT_TEAMS_CSV = 'result-teams.csv'
RESULT_PNG = 'graph.png'
RESULT_SVG = 'graph.svg'
RESULT_REGS_PNG = 'reggraph-{}.png'
RESULT_REGS_SVG = 'reggraph-{}.svg'
TEAM_NAME_LIMIT = 15
DATADIR = 'data'
COLORS_FILE = join(DATADIR, 'event-colors.csv')
REGIONS_FILE = join(DATADIR, 'regions.csv')
SEX_FILE = join(DATADIR, 'sex.csv')
TOPICS_FILE = join(DATADIR, 'topics.csv')
AUTOTEAMS_FILE = join(DATADIR, 'talent-autoteams.csv')
EVENT_TOPICS_FILE = join(DATADIR, 'events-topics.csv')
GITHUBS_FILE = join(DATADIR, 'github-users.csv')
RUKAMI_REST_TOPIC = 'Прочее'

# teaminfo indexes

TI_ORIGIN = 0
TI_EVENT = 1
TI_TEAM = 2
TI_TEAM_LABEL = 3
TI_TALENT_TEAM = 4
TI_FEMALE = 5
TI_SEX = 6
TI_REGIONS = 7
TI_WITH_REG = 8

# ------------------------------------------------------------------------------
# Data structure
# ------------------------------------------------------------------------------

TeamOrigins = {
    'НКФП':{
        'active': True,
        'type': 'hackathon',
        'season': None,
        'teams': join(DATADIR, 'talent-nkfp-teams-hash.csv'),
        'level': 1,
        'dates': join(DATADIR, 'talent-nkfp-dates.csv'),
        'selections': None,
        'limit': 10
    },
    'ПБ':{
        'active': True,
        'type': 'hackathon',
        'season': None,
        'teams': join(DATADIR, 'talent-pb-teams-hash.csv'),
        'level': 1,
        'dates': join(DATADIR, 'talent-pb-dates.csv'),
        'selections': None,
        'limit': 10
    },
    'ОРЗ':{
        'active': True,
        'type': 'projects',
        'season': None,
        'teams': join(DATADIR, 'talent-orz-teams-hash.csv'),
        'level': 1,
        'dates': join(DATADIR, 'talent-orz-dates.csv'),
        'selections': None,
        'limit': 10
    },
    'KRUZHOK.PRO': {
        'active': True,
        'type': 'hackathon',
        'season': None,
        'teams': join(DATADIR, 'talent-kruzhokpro-teams-hash.csv'),
        'level': 1,
        'dates': join(DATADIR, 'talent-kruzhokpro-dates.csv'),
        'selections': None,
        'limit': None
    },
    'FOSS': {
        'active': True,
        'type': 'projects',
        'season': None,
        'teams': join(DATADIR, 'talent-opensource-teams-hash.csv'),
        'level': 1,
        'dates': join(DATADIR, 'talent-opensource-dates.csv'),
        'selections': None,
        'limit': None
    },
    'ВОСТОК': {
        'active': True,
        'type': 'projects',
        'season': None,
        'teams': join(DATADIR, 'talent-vostok-teams-hash.csv'),
        'level': 1,
        'dates': join(DATADIR, 'talent-vostok-dates.csv'),
        'selections': None,
        'limit': None
    },
    'ДЕЖУРНЫЙ': {
        'active': True,
        'type': 'projects',
        'season': None,
        'teams': join(DATADIR, 'talent-planet-teams-hash.csv'),
        'level': 1,
        'dates': join(DATADIR, 'talent-planet-dates.csv'),
        'selections': None,
        'limit': None
    },
    'ТАЛАНТ-2035': {
        'active': True,
        'type': 'projects',
        'season': None,
        'teams': join(DATADIR, 'talent-2035-proj-teams-hash.csv'),
        'level': 1,
        'dates': join(DATADIR, 'talent-2035-proj-dates.csv'),
        'selections': None,
        'limit': None
    },
    'МОРРОБ': {
        'active': True,
        'type': 'contest',
        'season': None,
        'teams': join(DATADIR, 'talent-sea-teams-hash.csv'),
        'level': 1,
        'dates': join(DATADIR, 'talent-sea-dates.csv'),
        'selections': None,
        'limit': None
    },
    'УЧЕБУ': {
        'active': True,
        'type': 'projects',
        'season': None,
        'teams': join(DATADIR, 'talent-futsci-teams-hash.csv'),
        'level': 1,
        'dates': join(DATADIR, 'talent-futsci-dates.csv'),
        'selections': None,
        'limit': None
    },
    'AI-ACADEMY': {
        'active': True,
        'type': 'hackathon',
        'season': None,
        'teams': join(DATADIR, 'talent-ai-teams-hash.csv'),
        'level': 1,
        'dates': join(DATADIR, 'talent-ai-dates.csv'),
        'selections': None,
        'limit': None
    },
    'ИТ-КЛАСС': {
        'active': True,
        'type': 'hackathon',
        'season': None,
        'teams': join(DATADIR, 'talent-school-teams-hash.csv'),
        'level': 1,
        'dates': join(DATADIR, 'talent-school-dates.csv'),
        'selections': None,
        'limit': None
    },
    'КОСМОС': {
        'active': True,
        'type': 'contest',
        'season': None,
        'teams': join(DATADIR, 'talent-space-teams-hash.csv'),
        'level': 1,
        'dates': join(DATADIR, 'talent-space-dates.csv'),
        'selections': None,
        'limit': None
    },
    'ТЕХНОГТО': {
        'active': True,
        'type': 'contest',
        'season': None,
        'teams': join(DATADIR, 'talent-techgto-teams-hash.csv'),
        'level': 1,
        'dates': join(DATADIR, 'talent-techgto-dates.csv'),
        'selections': None,
        'limit': None
    },
    # its only event is counted in ПБ (see EventOrigins)
    'РСВ': {
        'active': False,
        'type': 'contest',
        'season': None,
        'teams': join(DATADIR, 'talent-rsv-teams-hash.csv'),
        'level': 1,
        'dates': join(DATADIR, 'talent-rsv-dates.csv'),
        'selections': None,
        'limit': None
    },
    'Rukami(отбор)': {
        'active': True,
        'type': 'projects',
        'season': None,
        'teams': join(DATADIR, 'rukami-teams-hash.csv'),
        'level': 1,
        'dates': datetime.date(2020, 9, 11),
        'selections': None,
        'limit': None
    },
    'Rukami(финал)': {
        'active': True,
        'type': 'projects',
        'season': None,
        'teams': join(DATADIR, 'rukami-final-teams-hash.csv'),
        'level': 1,
        'dates': datetime.date(2020, 11, 28),
        'selections': None,
        'limit': None
    },
    'ОНТИ-2018/19(2)': {
        'active': True,
        'type': 'onti',
        'season': 2018,
        'teams': join(DATADIR, 'onti-teams-1819-hash.csv'),
        'level': 1,
        'dates': datetime.date(2018, 11, 15),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-2018/19(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2018,
        'teams': join(DATADIR, 'onti-teams-1819-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2019, 3, 1),
        'selections': 'ОНТИ-2018/19(2)',
        'limit': 6
    },
    'ОНТИ-СТУД-2018/19(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2018,
        'teams': join(DATADIR, 'talent-onti-teams-stud-1819-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2019, 3, 1),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-2019/20(2)': {
        'active': True,
        'type': 'onti',
        'season': 2019,
        'teams': join(DATADIR, 'onti-teams-1920-hash.csv'),
        'level': 1,
        'dates': datetime.date(2019, 11, 15),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-2019/20(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2019,
        'teams': join(DATADIR, 'onti-teams-1920-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2020, 3, 1),
        'selections': 'ОНТИ-2019/20(2)',
        'limit': 6
    },
    'ОНТИ-СТУД-2019/20(2)': {
        'active': True,
        'type': 'onti',
        'season': 2019,
        'teams': join(DATADIR, 'talent-onti-teams-stud-1920-hash.csv'),
        'level': 1,
        'dates': datetime.date(2020, 3, 1),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-СТУД-2019/20(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2019,
        'teams': join(DATADIR, 'talent-onti-teams-stud-1920-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2020, 3, 1),
        'selections': 'ОНТИ-СТУД-2019/20(2)',
        'limit': 6
    },
    'ОНТИ-2020/21(2)': {
        'active': True,
        'type': 'onti',
        'season': 2020,
        'teams': join(DATADIR, 'talent-onti-teams-2021-hash.csv'),
        'level': 1,
        'dates': datetime.date(2020, 11, 15),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-2020/21(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2020,
        'teams': join(DATADIR, 'talent-onti-teams-2021-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2021, 3, 1),
        'selections': 'ОНТИ-2020/21(2)',
        'limit': 6
    },
    'ОНТИ-СТУД-2020/21': {
        'active': True,
        'type': 'onti',
        'season': 2020,
        'teams': join(DATADIR, 'talent-onti-teams-stud-2021-hash.csv'),
        'level': 1,
        'dates': datetime.date(2020, 11, 1),
        'selections': None,
        'limit': 6
    },    
    'ОНТИ-СТУД-2020/21(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2020,
        'teams': join(DATADIR, 'talent-onti-teams-stud-2021-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2021, 3, 1),
        'selections': 'ОНТИ-СТУД-2020/21',
        'limit': 6
    },
    'ОНТИ-2021/22(2)': {
        'active': True,
        'type': 'onti',
        'season': 2021,
        'teams': join(DATADIR, 'talent-onti-teams-2122-hash.csv'),
        'level': 1,
        'dates': datetime.date(2021, 11, 15),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-2021/22(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2021,
        'teams': join(DATADIR, 'talent-onti-teams-2122-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2022, 3, 1),
        'selections': 'ОНТИ-2021/22(2)',
        'limit': 6
    },
    'ОНТИ-СТУД-2021/22': {
        'active': True,
        'type': 'onti',
        'season': 2021,
        'teams': join(DATADIR, 'talent-onti-teams-stud-2122-hash.csv'),
        'level': 1,
        'dates': datetime.date(2021, 10, 1),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-СТУД-2021/22(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2021,
        'teams': join(DATADIR, 'talent-onti-teams-stud-2122-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2022, 3, 1),
        'selections': 'ОНТИ-СТУД-2021/22',
        'limit': 6
    },
    'ОНТИ-2022/23(2)': {
        'active': True,
        'type': 'onti',
        'season': 2022,
        'teams': join(DATADIR, 'talent-onti-teams-2223-hash.csv'),
        'level': 1,
        'dates': datetime.date(2022, 11, 15),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-2022/23(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2022,
        'teams': join(DATADIR, 'talent-onti-teams-2223-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2023, 3, 1),
        'selections': 'ОНТИ-2022/23(2)',
        'limit': 6
    },
    'ОНТИ-СТУД-2022/23': {
        'active': True,
        'type': 'onti',
        'season': 2022,
        'teams': join(DATADIR, 'talent-onti-teams-stud-2223-hash.csv'),
        'level': 1,
        'dates': datetime.date(2022, 10, 1),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-СТУД-2022/23(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2022,
        'teams': join(DATADIR, 'talent-onti-teams-stud-2223-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2023, 3, 1),
        'selections': 'ОНТИ-СТУД-2022/23',
        'limit': 6
    },
    'ОНТИ-ДЖУН-2022/23(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2022,
        'teams': join(DATADIR, 'talent-onti-teams-jun-2223-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2022, 12, 1),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-2023/24(2)': {
        'active': True,
        'type': 'onti',
        'season': 2023,
        'teams': join(DATADIR, 'talent-onti-teams-2324-hash.csv'),
        'level': 1,
        'dates': datetime.date(2023, 11, 15),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-СТУД-2023/24': {
        'active': True,
        'type': 'onti',
        'season': 2023,
        'teams': join(DATADIR, 'talent-onti-teams-stud-2324-hash.csv'),
        'level': 1,
        'dates': datetime.date(2023, 10, 1),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-ДЖУН-2023/24(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2023,
        'teams': join(DATADIR, 'talent-onti-teams-jun-2324-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2023, 12, 1),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-СТУД-2023/24(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2023,
        'teams': join(DATADIR, 'talent-onti-teams-stud-2324-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2024, 3, 1),
        'selections': 'ОНТИ-СТУД-2023/24',
        'limit': 6
    },
    'ОНТИ-2023/24(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2023,
        'teams': join(DATADIR, 'talent-onti-teams-2324-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2024, 3, 1),
        'selections': 'ОНТИ-2023/24(2)',
        'limit': 6
    },
    'ОНТИ-2024/25(2)': {
        'active': True,
        'type': 'onti',
        'season': 2024,
        'teams': join(DATADIR, 'talent-onti-teams-2425-hash.csv'),
        'level': 1,
        'dates': datetime.date(2024, 11, 1),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-СТУД-2024/25': {
        'active': True,
        'type': 'onti',
        'season': 2024,
        'teams': join(DATADIR, 'talent-onti-teams-stud-2425-hash.csv'),
        'level': 1,
        'dates': datetime.date(2024, 10, 1),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-ДЖУН-2024/25(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2024,
        'teams': join(DATADIR, 'talent-onti-teams-jun-2425-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2024, 12, 20),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-2024/25(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2024,
        'teams': join(DATADIR, 'talent-onti-teams-2425-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2025, 3, 1),
        'selections': 'ОНТИ-2024/25(2)',
        'limit': 6
    },
    'ОНТИ-СТУД-2024/25(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2024,
        'teams': join(DATADIR, 'talent-onti-teams-stud-2425-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2025, 4, 1),
        'selections': 'ОНТИ-СТУД-2024/25',
        'limit': 6
    },
    'ОНТИ-2025/26(2)': {
        'active': True,
        'type': 'onti',
        'season': 2025,
        'teams': join(DATADIR, 'talent-onti-teams-2526-hash.csv'),
        'level': 1,
        'dates': datetime.date(2025, 11, 1),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-СТУД-2025/26': {
        'active': True,
        'type': 'onti',
        'season': 2025,
        'teams': join(DATADIR, 'talent-onti-teams-stud-2526-hash.csv'),
        'level': 1,
        'dates': datetime.date(2025, 10, 1),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-ДЖУН-2025/26(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2025,
        'teams': join(DATADIR, 'talent-onti-teams-jun-2526-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2025, 12, 20),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-2025/26(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2025,
        'teams': join(DATADIR, 'talent-onti-teams-2526-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2026, 3, 1),
        'selections': 'ОНТИ-2025/26(2)',
        'limit': 6
    },
    'ОНТИ-СТУД-2025/26(Ф)': {
        'active': True,
        'type': 'onti',
        'season': 2025,
        'teams': join(DATADIR, 'talent-onti-teams-stud-2526-f-hash.csv'),
        'level': 1,
        'dates': datetime.date(2026, 4, 1),
        'selections': 'ОНТИ-СТУД-2025/26',
        'limit': 6
    },
    'ОНТИ-2026/27(2)': {
        'active': True,
        'type': 'onti',
        'season': 2026,
        'teams': join(DATADIR, 'talent-onti-teams-2627-hash.csv'),
        'level': 1,
        'dates': datetime.date(2026, 11, 1),
        'selections': None,
        'limit': 6
    },
    'ОНТИ-СТУД-2026/27': {
        'active': True,
        'type': 'onti',
        'season': 2026,
        'teams': join(DATADIR, 'talent-onti-teams-stud-2627-hash.csv'),
        'level': 1,
        'dates': datetime.date(2026, 10, 1),
        'selections': None,
        'limit': 6
    },
}

# events exported under several origins: the origin to count them in
EventOrigins = {
    'Настоящее будущее. Русская электроника': 'ВОСТОК',
    'Олимпиада "ПолитехОлимп"': 'ПБ'
}

def CONVERT_ORIGIN_NAME(origin):
    if origin.find('ОНТИ') == 0:
        return 'ОНТИ'
    elif origin.find('Rukami') == 0:
        return 'Rukami'
    else:
        return 'ПБ'

# ------------------------------------------------------------------------------
# Debugging and assertions
# ------------------------------------------------------------------------------

def debug(*s):
    if DEBUG:
        print(*s)

# ------------------------------------------------------------------------------
# CSV utilities
# ------------------------------------------------------------------------------
def read_participants(fname, prefix):
    participants = []
    reader = csv.reader(open(fname, encoding="utf-8"), delimiter=':')
    for row in reader:
        if len(row) < 3 or len(row) > 4:
            debug('file {} bad line {}'.format(fname, str(row)))
            continue
        if len(row[2].strip()) > 0:
            if len(row) == 4 and len(row[3]) > 0:
                teamid = int(row[3])
            else:
                teamid = None
            participants.append((row[0], prefix, row[1], row[2], teamid))
    return participants

def read_dates(fname):
    d = {}
    reader = csv.reader(open(fname, encoding="utf-8"), delimiter=':')
    for row in reader:
        if len(row) == 2:
            if row[1].find('-') == 4:
                # ISO date-time of the Talent export
                d[row[0]] = datetime.date.fromisoformat(row[1][0:10])
                continue
            datestr = row[1].split('.')
            year = int(datestr[2])
            month = int(datestr[1])
            day = int(datestr[0])
            d[row[0]] = datetime.date(year, month, day)
    return d

def read_colors(fname):
    colors = {}
    reader = csv.reader(open(fname, encoding="utf-8"), delimiter=':')
    for row in reader:
        if len(row) == 2:
            origin, color = row
            colors[origin] = color
    return colors

def read_regions(fname):
    users = {}
    reader = csv.reader(open(fname, encoding="utf-8"), delimiter=':')
    for row in reader:
        if len(row) == 2:
            user, code = row
            users[user] = int(code)
    return users

def read_githubs(fname):
    users = set([])
    reader = csv.reader(open(fname, encoding="utf-8"), delimiter=':')
    for row in reader:
        if len(row) == 1 and len(row[0]) > 0:
            users.add(hash(row[0]))
    return users

def read_autoteams(fname):
    autoteams = set([])
    reader = csv.reader(open(fname, encoding="utf-8"), delimiter=':')
    for row in reader:
        if len(row) == 1 and len(row[0]) > 0:
            autoteams.add(int(row[0]))
    return autoteams

def read_topics(fname):
    topics = {}
    topics_all = set()
    reader = csv.reader(open(fname, encoding="utf-8"), delimiter=':')
    for row in reader:
        if len(row) == 0:
            continue
        target = row[0]
        topics_all.add(target)
        for r in row:
            if r not in topics:
                topics[r] = set([])
            topics[r].add(target)
    return (topics_all, topics)

def read_event_topics(fname, topics, events):
    all_topics = {}
    for o in events:
        all_topics[o] = {}
    reader = csv.reader(open(fname, encoding="utf-8"), delimiter=':')
    for row in reader:
        if len(row) == 2:
            origin, event = row
            if event not in topics:
                debug('event {} is not in topics'.format(event))
                continue
            all_topics[origin][event] = topics[event]
        elif len(row) > 2:
            origin, event = row[0:2]
            s = set([])
            for r in row[2:]:
                assert len(r) > 0, row
                assert r in topics, r
                s.update(topics[r])
            all_topics[origin][event] = s
        else:
            debug('bad event topic row {}'.format(row))
            exit(1)
    for rukami in ('Rukami(отбор)','Rukami(финал)'):    
        for e in events[rukami]:
            assert e in topics, e
            all_topics[rukami][e] = topics[e]
    return all_topics

def convert_sex(n, m, s):
    if len(s.strip()) != 0:
        if s != 'm' and s != 'w':
            debug('unsupported sex {}'.format(s))
            return None
        return s
    if len(m) > 0:
        if s.rfind('вич') == len(s) - len('вич'):
            return 'm'
        if s.rfind('вна') == len(s) - len('вна'):
            return 'w'
    return None

name_sex_cache = {}
def read_sex(fname):
    sex = {}
    reader = csv.reader(open(fname, encoding="utf-8"), delimiter=':')
    notfound = {}
    for row in reader:
        if len(row) == 4:
            h, n, m, s = row
            s = convert_sex(n, m, s)
            if s:
                if len(n) > 0:
                    if n not in name_sex_cache:
                        name_sex_cache[n] = {}
                        name_sex_cache[n]['m'] = 0
                        name_sex_cache[n]['w'] = 0
                    name_sex_cache[n][s] += 1
                sex[hash(h)] = s
            else:
                notfound[hash(h)] = n
    for h, n in notfound.items():
        if len(n) > 0 and n in name_sex_cache:
            s1 = name_sex_cache[n]['m']
            s2 = name_sex_cache[n]['w']
            if s1 != s2:
                sex[h] = 'm' if s1 > s2 else 'w'
    return sex

def save_csv(fname, data):
    debug('saving csv {}...'.format(fname))
    with open(fname, 'w', newline='', encoding="utf-8") as csvfile:
        writer = csv.writer(csvfile, delimiter=':',
                            quotechar='"', quoting=csv.QUOTE_MINIMAL)
        writer.writerows(data)

# ------------------------------------------------------------------------------
# Data initializers
# ------------------------------------------------------------------------------

def init_teams():
    for origin in TeamOrigins.values():
        if not origin['active']:
            continue
        if isinstance(origin['dates'], str):
            origin['dates'] = read_dates(origin['dates'])

def read_teams(regions, githubs, sex, colors):
    participants = []
    for origin,data in TeamOrigins.items():
        if not data['active']:
            continue
        data['color'] = colors[origin]
        participants += read_participants(data['teams'],
                                          origin)
    debug('participants:', len(participants))
    if USE_GITHUB:
        debug('githubs:', len(githubs))
    
    all_events = {}

    teaminfo = {}
    teams = {}
    emails = {}
    has_regions = 0
    has_github = 0
    reg_filter = 0
    have_sex = 0
    female = 0
    event_teams = {}

    for p in participants:
        email, origin, event, team, team_talent_id = p
        if EventOrigins.get(event, origin) != origin:
            continue

        origininfo = TeamOrigins[origin]
        if origin.find('Rukami') == 0 and len(event) == 0:
            event = RUKAMI_REST_TOPIC

        assert len(event) > 0, p
        
        # check date costistency
        if origin not in all_events:
            all_events[origin] = set([])
            assert (isinstance(origininfo['dates'], datetime.date) or
                    event in origininfo['dates']), 'no date available for event {}:{}'.format(origin, event)
        all_events[origin].add(event)
        if (origin + event) not in event_teams:
            event_teams[origin + event] = 0
        
        emailhash = hash(email)
        if emailhash in sex: 
            emailsex = sex[emailhash]
        else:
            emailsex = '?'
        fem = int(emailsex == 'w')
        known_sex = int(emailsex != '?')
        teamhash = hash(origin + event + team)
        if teamhash not in teaminfo:
            teaminfo[teamhash] = ([origin, event, team] +
                                  [team if len(team) < TEAM_NAME_LIMIT else team[0:TEAM_NAME_LIMIT] + '...'] +
                                  [team_talent_id, 0, 0, set([]), 0])
            event_teams[origin + event] += 1
        if teamhash not in teams:
            teams[teamhash] = set([])
        if emailhash not in teams[teamhash]:
            teams[teamhash].add(emailhash)
            teaminfo[teamhash][TI_FEMALE] += fem
            teaminfo[teamhash][TI_SEX] += known_sex

        if emailhash not in emails:
            emails[emailhash] = email
            female += fem
            have_sex += known_sex
            if email in regions:
                has_regions += 1
                reg = regions[email]
                if FILTER_REGIONS and reg in FILTER_REGIONS:
                    reg_filter += 1
                teaminfo[teamhash][TI_REGIONS].add(reg)
                teaminfo[teamhash][TI_WITH_REG] += 1
            if USE_GITHUB:
                if emailhash in githubs:
                    has_github += 1

    if USE_TOPICS:
        topics_all, topics = read_topics(TOPICS_FILE)
        event_topics = read_event_topics(EVENT_TOPICS_FILE, topics, all_events)
    else:
        topics_all = event_topics = None
        
    debug('events:')
    sum_events = 0
    for o,events in all_events.items():
        if FILTER_ORIGIN and o not in FILTER_ORIGIN:
            continue 
        debug('\t{}: {}'.format(o, len(events)))
        for e in events:
            oe = o + e
            debug('\t\t{}: {} teams'.format(e, event_teams[oe] if oe in event_teams else oe))
        sum_events += len(events)
#        for e in events:
#            debug('\t\t{}: [{}]'.format(e, '|'.join(event_topics[o][e])))
    debug('total events:', sum_events)
    debug('students:', len(emails))
    debug('students with sex:', have_sex)
    debug('female students:', female)
    debug('students with regions:', has_regions)
    if USE_GITHUB:
        debug('students with github:', has_github)
    if FILTER_REGIONS:
        debug('students with filter {}: {}'.format(FILTER_REGIONS, reg_filter))
    debug('teams:', len(teams))
    
    teams_in_talentdb = 0
    for t in teams.keys():
        talent_team = teaminfo[t][TI_TALENT_TEAM]
        if talent_team:
            teams_in_talentdb += 1
    debug('teams in talent db:', teams_in_talentdb)

    # drop bad teams

    to_delete = []
    goptar_teams = set([])
    for t,e in teams.items():
        size = len(e)
        origininfo = TeamOrigins[teaminfo[t][TI_ORIGIN]]
        if size == 1 or origininfo['limit'] and size > origininfo['limit']:
            to_delete.append(t)
        else:
            if FILTER_REGIONS:
                found = False
                for emailhash in e:
                    email = emails[emailhash]
                    if email in regions and regions[email] in FILTER_REGIONS:
                        found = True
                if not found:
                    to_delete.append(t)
            if FILTER_PARTICIPANT:
                found = False
                for emailhash in e:
                    email = emails[emailhash]
                    if email == FILTER_PARTICIPANT:
                        found = True
                if not found:
                    to_delete.append(t)
            if FILTER_TYPE is not None:
                typ = origininfo['type']
                if typ not in FILTER_TYPE:
                    to_delete.append(t)
    for t in to_delete:
        del teams[t]

    debug('teams after cleaning:', len(teams))

    teams_in_talentdb = 0
    teams_onti = 0
    teams_pb = 0
    teams_rest = 0
    for t in teams.keys():
        ti = teaminfo[t]
        talent_team = ti[TI_TALENT_TEAM]
        if talent_team:
            teams_in_talentdb += 1
        origin = ti[TI_ORIGIN]
        if origin.find('ОНТИ') == 0:
            teams_onti += 1
        elif origin.find('ПБ') == 0:
            teams_pb += 1
        else:
            teams_rest += 1
            
    debug('teams in talent db after cleaning:', teams_in_talentdb)

    regions_same = 0
    regions_diff = 0
    regions_part = 0
    regions_none = 0
    for t in teams.keys():
        ti = teaminfo[t]
        regs = len(ti[TI_REGIONS])
        all_regs = ti[TI_WITH_REG]
        team_size = len(teams[t])
        if regs == 0:
            regions_none += 1
            ti[TI_REGIONS] = 0
        elif regs == 1:
            if all_regs >= team_size / 2:
                regions_same += 1
                ti[TI_REGIONS] = 2
            else:
                regions_part += 1
                ti[TI_REGIONS] = 1
        else:
            if all_regs >= team_size / 2:
                regions_diff += 1
                ti[TI_REGIONS] = 3
            else:
                regions_part += 1
                ti[TI_REGIONS] = 1

    if USE_TOPICS:
        teams_by_topics = {}
        for t in teams:
            origin, event = teaminfo[t][0:2]
            tops = event_topics[origin][event]
            for top in tops:
                if top not in teams_by_topics:
                    teams_by_topics[top] = {}
                o = CONVERT_ORIGIN_NAME(origin)    
                if o not in teams_by_topics[top]:
                    teams_by_topics[top][o] = 0
                teams_by_topics[top][o] += 1

        debug('team topics:')
        for top in sorted(teams_by_topics.keys()):
            tt = teams_by_topics[top]
            project_parts = []
            if 'ПБ' in tt:
                project_parts.append('ПБ ' + str(tt['ПБ']))
            if 'Rukami' in tt:
                project_parts.append('Rukami ' + str(tt['Rukami']))
            debug('{}:{}:{}'.format(top,
                                    tt['ОНТИ'] if 'ОНТИ' in tt else '',
                                    ','.join(project_parts)))
    teamsizes = {}
    teamsizes_onti = {}
    teamsizes_pb = {}
    teamsizes_rest = {}
    for t,e in teams.items():
        origin, event = teaminfo[t][0:2]
        num = len(e)
        if num in teamsizes:
            teamsizes[num] += 1
        else:
            teamsizes[num] = 1
        if origin.find('ОНТИ') == 0:
            if num in teamsizes_onti:
                teamsizes_onti[num] += 1
            else:
                teamsizes_onti[num] = 1
        elif origin.find('ПБ') == 0:
            if num in teamsizes_pb:
                teamsizes_pb[num] += 1
            else:
                teamsizes_pb[num] = 1
        else:
            if num in teamsizes_rest:
                teamsizes_rest[num] += 1
            else:
                teamsizes_rest[num] = 1

    debug()
    if len(teams) > 0:
        debug('teams with the same region:', regions_same, int(100.0 * float(regions_same) / float(len(teams))), '%')
        debug('teams with diff regions:', regions_diff, int(100.0 * float(regions_diff) / float(len(teams))), '%')
        debug('teams with bad region info:', regions_part, int(100.0 * float(regions_part) / float(len(teams))),'%')
        debug('teams with w/o region:', regions_none, int(100.0 * float(regions_none) / float(len(teams))), '%')
    debug()
    debug('team types:')
    debug('onti', teams_onti)
    debug('pb', teams_pb)
    debug('rest', teams_rest)
                
    debug()
    debug('team sizes:')
    for num in sorted(teamsizes.keys(), reverse=True):
        debug('{}: {}'.format(num, teamsizes[num]))
    debug()
    debug('onti team sizes:')
    for num in sorted(teamsizes_onti.keys(), reverse=True):
        debug('{}: {}'.format(num, teamsizes_onti[num]))
    debug()
    debug('pb team sizes:')
    for num in sorted(teamsizes_pb.keys(), reverse=True):
        debug('{}: {}'.format(num, teamsizes_pb[num]))
    debug()
    debug('rest team sizes:')
    for num in sorted(teamsizes_rest.keys(), reverse=True):
        debug('{}: {}'.format(num, teamsizes_rest[num]))

    if USE_GITHUB:
        debug()
        debug('github teams:')
        gh_once = 0
        gh_all = 0
        for t,e in teams.items():
            check_once = False
            check_all = True
            for email in e:
                if email in githubs:
                    check_once = True
                else:
                    check_all = False
            if check_once:
                gh_once += 1
            if check_all:
                gh_all += 1
        debug('github present teams:', gh_once)
        debug('github whole teams:', gh_all)
        summary['github'] = (has_github, gh_once, gh_all)

    summary['students'] = len(emails)
    summary['female'] = female
    summary['have_sex'] = have_sex
    summary['with_regions'] = has_regions
    summary['events'] = sum_events
    summary['teams'] = len(teams)
    summary['types'] = (teams_onti, teams_pb, teams_rest)
    summary['sizes'] = (teamsizes, teamsizes_onti, teamsizes_pb, teamsizes_rest)
    summary['regions'] = (regions_same, regions_diff, regions_part, regions_none)

    return teams, teaminfo, emails, event_topics

# ------------------------------------------------------------------------------
# Graph construction
# ------------------------------------------------------------------------------

def team_date(ti):
    origininfo = TeamOrigins[ti[TI_ORIGIN]]
    if isinstance(origininfo['dates'], datetime.date):
        return origininfo['dates']
    return origininfo['dates'][ti[TI_EVENT]]

def early_team(t1, t2, teaminfo):
    t1date = team_date(teaminfo[t1])
    t2date = team_date(teaminfo[t2])
    if t1date <= t2date:
        return t1
    else:
        return t2

sex_color_cache = {}
def get_sex_color(teaminfo):
    fem = teaminfo[TI_FEMALE]
    sex = teaminfo[TI_SEX]
    if sex == 0:
        return 'grey'
    key = fem + sex * 100
    if key in sex_color_cache:
        return sex_color_cache[key]
    fem_prop = float(fem) / sex
    #fem_prop = random.random()
    if fem_prop <= 0.5:
        color = "#{:02x}{:02x}{:02x}".format(int(255.0 * 2.0 * fem_prop), 0, 255)
    else:
        color = "#{:02x}{:02x}{:02x}".format(255, 0, int(255.0 * 2.0 * (1.0 - fem_prop)))
    sex_color_cache[key] = color
    return color

def get_reg_color(teaminfo):
    # region category of read_teams(): 0 none, 1 partial, 2 same, 3 different
    cat = teaminfo[TI_REGIONS]
    if cat <= 1:
        return 'grey'
    elif cat == 2:
        return '#7a16ff'
    elif cat == 3:
        return '#3badff'
    else:
        assert False, 'bad region category {}'.format(cat)

def selection_pair(ti1, ti2):
    # a selection stage and a final of one event (an ONTI season)
    o1 = TeamOrigins[ti1[TI_ORIGIN]]
    o2 = TeamOrigins[ti2[TI_ORIGIN]]
    if o1['type'] == 'onti' and o2['type'] == 'onti' and o1['season'] == o2['season']:
        return True
    if ti1[TI_ORIGIN] == ti2[TI_ORIGIN] and o1['type'] != 'onti' and o1['selections']:
        events = sorted((ti1[TI_EVENT], ti2[TI_EVENT]))
        return events[0] in o1['selections'] and events[1] == o1['selections'][events[0]]
    return False

def region_picture_size(num_teams):
    for max_teams, size in REGION_PICTURE_SIZES:
        if max_teams is None or num_teams <= max_teams:
            return size

def build_graph(teams, teaminfo, emails, regions, event_topics, autoteams):
    team_graph_edges = {}
    matched_emails = {}
    g = None
    teamindexes = {}
    # the graph is created at once from these lists
    vertex_attrs = {'color': [], 'size': [], 'team': []}
    if PLOT_LABELS:
        vertex_attrs['label'] = []
        vertex_attrs['label_color'] = []
    graph_edges = []
    edge_weights = []

    debug('calculating graph...')
    # rich O(N^2) algorithm, each pair of teams once
    team_list = list(teams.items())
    for i1, (t1, t1emails) in enumerate(team_list):

        ti1 = teaminfo[t1]
        t1origin = ti1[TI_ORIGIN]
        t1event = ti1[TI_EVENT]
        t1name = ti1[TI_TEAM_LABEL]
        t1origininfo = TeamOrigins[t1origin]
        t1talentteam = ti1[TI_TALENT_TEAM]
        if BUILD_GRAPH:
            t1level = t1origininfo['level']
            if COLOR_SCHEME == 'events':
                t1color = t1origininfo['color']
            elif COLOR_SCHEME == 'sex':
                t1color = get_sex_color(ti1)
            elif COLOR_SCHEME == 'reg':
                t1color = get_reg_color(ti1)
            else:
                assert False, "bad color scheme {}".format(COLOR_SCHEME)
            t1date = t1origininfo['dates'] if isinstance(t1origininfo['dates'], datetime.date) else t1origininfo['dates'][t1event] 

        for t2, t2emails in team_list[i1 + 1:]:

            ti2 = teaminfo[t2]
            t2origin = ti2[TI_ORIGIN]
            t2event = ti2[TI_EVENT]
            t2origininfo = TeamOrigins[t2origin]
            t2talentteam = ti2[TI_TALENT_TEAM]
            if BUILD_GRAPH:
                t2name = ti2[3]
                t2level = t2origininfo['level']
                if COLOR_SCHEME == 'events':
                    t2color = t2origininfo['color']
                elif COLOR_SCHEME == 'sex':
                    t2color = get_sex_color(ti2)
                elif COLOR_SCHEME == 'reg':
                    t2color = get_reg_color(ti2)
                else:
                    assert False, "bad color scheme {}".format(COLOR_SCHEME)
                t2date = t2origininfo['dates'] if isinstance(t2origininfo['dates'], datetime.date) else t2origininfo['dates'][t2event]

            if t1origin == t2origin and t1event == t2event:
                # skip team interconnections in the common event
                continue
            if FILTER_ORIGIN and t1origin not in FILTER_ORIGIN and t2origin not in FILTER_ORIGIN:
                # if origin filter is set skip the rest
                continue

            common_emails = t1emails & t2emails
            common_len = len(common_emails)
            if common_len >= TEAM_SIZE:
                key = sorted((t1, t2))
                keyhash = hash(str(key))
                emailshash = hash(','.join(map(str, sorted(common_emails))))
                if keyhash not in team_graph_edges:
                    team_graph_edges[keyhash] = key
                if emailshash not in matched_emails:
                    matched_emails[emailshash] = (common_emails, set([keyhash]))
                else:
                    matched_emails[emailshash][1].add(keyhash)
            
            if SKIP_SELECTION and selection_pair(ti1, ti2):
                # skip connections between selection stages and final stages
                continue

            if BUILD_GRAPH and (FULL_GRAPH and common_len > 0 or
                                not FULL_GRAPH and common_len >= TEAM_SIZE):
                if t1 not in teamindexes:
                    teamindexes[t1] = t1idx = len(vertex_attrs['team'])
                    if PLOT_LABELS:
                        vertex_attrs['label'].append(t1name)
                        vertex_attrs['label_color'].append(LABELS_COLOR)
                    vertex_attrs['color'].append(t1color)
                    vertex_attrs['size'].append(len(t1emails))
                    vertex_attrs['team'].append(t1)
                else:
                    t1idx = teamindexes[t1]
                if t2 not in teamindexes:
                    teamindexes[t2] = t2idx = len(vertex_attrs['team'])
                    if PLOT_LABELS:
                        vertex_attrs['label'].append(t2name)
                        vertex_attrs['label_color'].append(LABELS_COLOR)
                    vertex_attrs['color'].append(t2color)
                    vertex_attrs['size'].append(len(t2emails))
                    vertex_attrs['team'].append(t2)
                else:
                    t2idx = teamindexes[t2]
                if t1date < t2date:
                    graph_edges.append((t1idx, t2idx))
                else:
                    graph_edges.append((t2idx, t1idx))
                edge_weights.append(len(common_emails))
                
    if BUILD_GRAPH:
        g = igraph.Graph(n=len(vertex_attrs['team']), edges=graph_edges, directed=True,
                         vertex_attrs=vertex_attrs,
                         edge_attrs={'weight': edge_weights,
                                     'color': [EDGES_COLOR] * len(graph_edges)})
        debug()
        debug('graph size: v {} e {}'.format(g.vcount(), g.ecount()))            
        debug('teams in graph', len(teamindexes))
        summary['graph'] = (g.vcount(), g.ecount())

        if CALCULATE_CLUSTERS and g.vcount() == 0:
            # igraph 0.9 fails on the giant cluster of an empty graph
            summary['clusters'] = (0, 0, 0, 0)
        elif CALCULATE_CLUSTERS:
            debug('calculating clusters...')
            # connected_components() replaced clusters() in igraph 0.10
            if hasattr(g, 'connected_components'):
                c = g.connected_components(mode='weak')
            else:
                c = g.clusters(mode='weak')
            debug('clusters:', len(c))
            giant = c.giant()
            debug('the giant cluster: v {} e {}'.format(giant.vcount(), giant.ecount()))

            giant_students = set([])
            for t in giant.vs['team']:
                assert t in teams
                for e in teams[t]:
                    if not e in giant_students:
                        giant_students.add(e)
        
            debug('the giant cluster students:', len(giant_students))
            summary['clusters'] = (len(c), giant.vcount(), giant.ecount(), len(giant_students))

    # counters
    matches = {}
    matches_onti = {}
    matches_pb = {}
    matches_onti_plus_pb = {}
    matches_pb_plus_onti = {}
    matches_3plus = {}
    matches_3_in_4 = {}
    matches_3_in_4_regs = {}
    paths = {}
    paths_onti = {}

    debug()
    debug('building output...')
    teamids = set([])

    csv_data = []
    csv_data.append(['team from', 'team to', 'event', 'team name', 'participants', 'ids', 'females', 'sex set', 'regions'])
    
    teams_by_topics_int = {}
    teams_by_topics_union = {}

    topics_int_start = {}
    topics_union_start = {}

    mixed_paths = 0
    finals_2021_num = 0
    onti_only = 0
    pb_only = 0
    
    double_onti = []
    onti_plus_pb = []
    pb_plus_onti = []
    events_34 = []
    events_5plus = []
    events_3_in_4 = []
    formal_final = []
    matches2 = []
    matches3 = []
    matches4 = []
    matches5plus = []

    for eh, keyhashes in matched_emails.items():
        m_emails = tuple(keyhashes[0])
        num = len(m_emails)
        if num in matches:
            matches[num] += 1
        else:
            matches[num] = 1
        teams_to_print = set([])
        start_team = None
        for keyhash in tuple(keyhashes[1]):
            teamkey = team_graph_edges[keyhash]
            t1, t2 = teamkey
            if start_team is None:
                start_team = early_team(t1, t2, teaminfo)
            else:
                if t1 not in teams_to_print:
                    start_team = early_team(t1, start_team, teaminfo)
                if t2 not in teams_to_print:
                    start_team = early_team(t2, start_team, teaminfo)
            teams_to_print.add(t1)
            teams_to_print.add(t2)

        if FILTER_PARTICIPANT:
            for eml in m_emails:
                if emails[eml] == FILTER_PARTICIPANT:
                    path = []
                    for t in teams_to_print:
                        ti = teaminfo[t]
                        path.append(ti[TI_ORIGIN]+'-'+ti[TI_EVENT])
                    debug("participant's team paths:",' '.join(path))
    
        num2 = len(teams_to_print)

        # multiple events
        # ONTI finals
        # formal teams in finals
        origins = set([])
        onti_seasons = set([])
        onti_autoteams = set([])
        onti_finals = set([])
        onti_full_seasons = set([])
        final_re = re.compile(r'ОНТИ.*\(Ф\)')
        final_2021 = False
        # date order: the autoteam check below takes the first team of a season
        for t in sorted(teams_to_print, key=lambda t: (team_date(teaminfo[t]), teaminfo[t][0:3])):
            ti = teaminfo[t]
            origin = ti[TI_ORIGIN]
            if origin.find('ОНТИ') == 0:
                origins.add('ОНТИ')
                season = TeamOrigins[origin]['season']
                if final_re.match(origin):
                    onti_finals.add(season)
                    if season == 2021:
                        final_2021 = True
                if season in onti_seasons:
                    onti_full_seasons.add(season)
                else:
                    onti_seasons.add(season)
                    if ti[TI_TALENT_TEAM] and ti[TI_TALENT_TEAM] in autoteams:
                        onti_autoteams.add(season)
            else:
                origins.add(origin)
        target_num = num2 - len(onti_full_seasons)
        if final_2021:
            finals_2021_num += 1
        if 'ОНТИ' in origins:
            if len(origins) == 1:
                if target_num >= 3:
                    if num in matches_onti:
                        matches_onti[num] += 1
                    else:
                        matches_onti[num] = 1
                onti_only += 1
            if len(origins) >= 2:
                mixed_paths += 1
        if 'ПБ' in origins and len(origins) == 1:
            pb_only += 1
            if target_num >= 3:
                if num in matches_pb:
                    matches_pb[num] += 1
                else:
                    matches_pb[num] = 1
        if len(onti_finals) >= 2:
            double_onti.append((m_emails, teams_to_print))
        if len(onti_autoteams & onti_finals) > 0:
            formal_final.append((m_emails, teams_to_print))

        if target_num >= 2:
            if num == 2:
                matches2.append((m_emails, teams_to_print))
            elif num == 3:
                matches3.append((m_emails, teams_to_print))
            elif num == 4:
                matches4.append((m_emails, teams_to_print))
            elif num >= 5:
                matches5plus.append((m_emails, teams_to_print))

            if 3 <= target_num <= 4:
                events_34.append((m_emails, teams_to_print))
            elif target_num >= 5:
                events_5plus.append((m_emails, teams_to_print))

        if target_num >= 3:
            if num not in matches_3plus:
                matches_3plus[num] = 0
            matches_3plus[num] += 1
        if target_num >= 4 and num >= 3:
            if num not in matches_3_in_4:
                matches_3_in_4[num] = 0
            matches_3_in_4[num] += 1
            diff_regs = set([])
            for eml in m_emails:
                eml2 = emails[eml]
                if eml2 in regions:
                    reg = regions[eml2]
                    diff_regs.add(reg)
            if len(diff_regs) >= 2:
                events_3_in_4.append((m_emails, teams_to_print))
                if num not in matches_3_in_4_regs:
                    matches_3_in_4_regs[num] = 0
                matches_3_in_4_regs[num] += 1

        # NTI+PB
        start_ti = teaminfo[start_team]
        start_origin = start_ti[TI_ORIGIN]
        onti_first = start_origin.find('ОНТИ') == 0
        was_onti = onti_first
        was_pb = False
        for t in teams_to_print:
            ti = teaminfo[t]
            origin = ti[TI_ORIGIN]
            if not was_onti and origin.find('ОНТИ') == 0:
                was_onti = True
            if not was_pb and origin == 'ПБ':
                was_pb = True
        if was_onti and was_pb:
            if onti_first:
                onti_plus_pb.append((m_emails, teams_to_print))
                if target_num >= 3:
                    if num in matches_onti_plus_pb:
                        matches_onti_plus_pb[num] += 1
                    else:
                        matches_onti_plus_pb[num] = 1
            else:
                pb_plus_onti.append((m_emails, teams_to_print))
                if target_num >= 3:
                    if num in matches_pb_plus_onti:
                        matches_pb_plus_onti[num] += 1
                    else:
                        matches_pb_plus_onti[num] = 1

        if num2 in paths:
            paths[num2] += 1
        else:
            paths[num2] = 1
        if target_num in paths_onti:
            paths_onti[target_num] += 1
        else:
            paths_onti[target_num] = 1
            
        start_origin, start_event = teaminfo[start_team][0:2]

        if USE_TOPICS:
            start_origin_top = event_topics[start_origin][start_event]

            topics_int = set([])
            topics_union = set([])
            first = True
            for teamkey in tuple(teams_to_print):
                origin, event = teaminfo[teamkey][0:2]
                et = event_topics[origin][event]
                date = TeamOrigins[origin]['dates']
                if not isinstance(date, datetime.date):
                    date = date[event]
                if first:
                    topics_int = topics_union = et
                    first = False
                else:
                    topics_int = topics_int & et
                    topics_union = topics_union | et
                
            o1 = CONVERT_ORIGIN_NAME(start_origin)
            for top in topics_int:
                if top not in teams_by_topics_int:
                    teams_by_topics_int[top] = 0
                    teams_by_topics_int[top] += 1
                if top not in topics_int_start:
                    topics_int_start[top] = {}
                if o1 not in topics_int_start[top]:
                    topics_int_start[top][o1] = 0
                    topics_int_start[top][o1] += 1
            for top in topics_union:
                if top not in teams_by_topics_union:
                    teams_by_topics_union[top] = 0
                    teams_by_topics_union[top] += 1
                if top not in topics_union_start:
                    topics_union_start[top] = {}
                if o1 not in topics_union_start[top]:
                    topics_union_start[top][o1] = 0
                    topics_union_start[top][o1] += 1
        if SAVE_CSV:
            data = []
            strings = []
            for eml in m_emails:
                strings.append(emails[eml])
            data.append('|'.join(strings))
            data.append(len(teams_to_print))
            strings = []
            for t in teams_to_print:
                strings.append(hex(abs(t))[2:])
            data.append('|'.join(strings))
            csv_data.append(data)

    teams_csv_data = []
    teams_csv_data.append(['team id', 'origin', 'event', 'team name', 'participants', 'ids', 'females', 'sex set', 'regions'])
    if SAVE_CSV:
        for t,temails in teams.items():
            ti = teaminfo[t]
            data = []
            data.append(hex(abs(t))[2:])
            data.append(ti[TI_ORIGIN])
            data.append(ti[TI_EVENT])
            data.append(ti[TI_TEAM_LABEL])
            data.append(len(temails))
            email_strings = []
            for e in temails:
                email_strings.append(emails[e])
            data.append('|'.join(email_strings))
            data.append(ti[TI_FEMALE])
            data.append(ti[TI_SEX])
            data.append(ti[TI_REGIONS])
            teams_csv_data.append(data)

    debug()
    debug('matches teams:', len(matched_emails))
    debug('matches team size:')
    for num in sorted(matches.keys(), reverse=True):
        debug('{}: {}'.format(num, matches[num]))
    debug('matches 3+ events team size (ONTI only):')
    for num in sorted(matches_onti.keys(), reverse=True):
        debug('{}: {}'.format(num, matches_onti[num]))
    debug('matches 3+ events team size (PB only):')
    for num in sorted(matches_pb.keys(), reverse=True):
        debug('{}: {}'.format(num, matches_pb[num]))
    debug('matches 3+ events team size (ONTI->PB):')
    for num in sorted(matches_onti_plus_pb.keys(), reverse=True):
        debug('{}: {}'.format(num, matches_onti_plus_pb[num]))
    debug('matches 3+ events team size (PB->ONTI):')
    for num in sorted(matches_pb_plus_onti.keys(), reverse=True):
        debug('{}: {}'.format(num, matches_pb_plus_onti[num]))
    debug('events 3 in 4 + reg 2+:', len(events_3_in_4))
    debug('team sequences:')
    plus3 = 0
    for num in sorted(paths.keys(), reverse=True):
        if num > 2:
            plus3 += paths[num]
        debug('{}: {} ({})'.format(num, paths[num], paths_onti[num] if num in paths_onti else 0))
    debug('3+: {}'.format(plus3))
    debug()
    debug('ONTI+x: {}'.format(mixed_paths))
    debug('ONTI-f-2021: {}'.format(finals_2021_num))

    debug('only ONTI: {}'.format(onti_only))
    debug('only PB: {}'.format(pb_only))
    debug('double ONTI finals: {}'.format(len(double_onti)))
    debug('ONTI+PB: {}'.format(len(onti_plus_pb)))
    debug('PB+ONTI: {}'.format(len(pb_plus_onti)))
    debug('3-4 events: {}'.format(len(events_34)))
    debug('5+ events: {}'.format(len(events_5plus)))
    debug('ONTI final with formal teams: {}'.format(len(formal_final)))
    debug('matches 2+ events of 2 teams: {}'.format(len(matches2)))
    debug('matches 2+ events of 3 teams: {}'.format(len(matches3)))
    debug('matches 2+ events of 4 teams: {}'.format(len(matches4)))
    debug('matches 2+ events of 5+ teams: {}'.format(len(matches5plus)))

    summary['matches'] = len(matched_emails)
    summary['mixed_paths'] = mixed_paths
    summary['onti_only'] = onti_only
    summary['pb_only'] = pb_only
    summary['onti_plus_pb'] = len(onti_plus_pb)
    summary['pb_plus_onti'] = len(pb_plus_onti)
    summary['double_onti'] = len(double_onti)
    summary['formal_final'] = len(formal_final)
    summary['events_34'] = len(events_34)
    summary['events_5plus'] = len(events_5plus)
    summary['matches_sizes'] = matches
    summary['matches_events'] = paths_onti
    summary['matches_onti'] = matches_onti
    summary['matches_pb'] = matches_pb
    summary['matches_onti_plus_pb'] = matches_onti_plus_pb
    summary['matches_pb_plus_onti'] = matches_pb_plus_onti
    summary['matches_3plus'] = matches_3plus
    summary['matches_3_in_4'] = matches_3_in_4
    summary['matches_3_in_4_regs'] = matches_3_in_4_regs

    sets_to_export = {
        1: events_3_in_4
        # 1: double_onti,
        # 2: onti_plus_pb,
        # 3: pb_plus_onti,
        # 4: events_34,
        # 5: events_5plus,
        # 6: formal_final,
        # 7: matches2,
        # 8: matches3,
        # 9: matches4,
        # 10: matches5plus,        
    }
    nontalent_teams_to_export = []
    nontalent_num = 1
    data_to_export = []
    for s, tms in sets_to_export.items():
        match_num = 0
        for match_emails, teamgroups in tms:
            data = []
            data.append(s)
            data.append(match_num)
            data.append(len(match_emails))
            match_num += 1
            for t in teamgroups:
                ti = teaminfo[t]
                if ti[TI_TALENT_TEAM]:
                    data.append(ti[TI_TALENT_TEAM])
                else:
                    data.append('N{}'.format(nontalent_num))
                    emls = []
                    for e in teams[t]:
                        emls.append(emails[e])
                    new_team = [nontalent_num] + ti[0:3] + [len(emls)] + emls
                    nontalent_teams_to_export.append(new_team)
                    nontalent_num += 1
            data_to_export.append(data)

    if USE_TOPICS:
        debug('matches team topics:')
        for top in sorted(teams_by_topics_union.keys()):
            parts1 = []
            parts2 = []
            for o in ('ОНТИ', 'ПБ', 'Rukami'):
                if top in topics_int_start and o in topics_int_start[top]:
                    parts1.append(o + ' ' + str(topics_int_start[top][o]))
                if top in topics_union_start and o in topics_union_start[top]:
                    parts2.append(o + ' ' + str(topics_union_start[top][o]))
                debug('{}:{} ({}):{} ({})'.format(top,
                                                  teams_by_topics_union[top],
                                                  ','.join(parts2),
                                                  teams_by_topics_int[top] if top in teams_by_topics_int else '',
                                                  ','.join(parts1)))
    data = {}            
    if SAVE_CSV:
        data['csv'] = csv_data
        data['teams_csv'] = teams_csv_data
    data['results'] = data_to_export
    data['teams'] = nontalent_teams_to_export
    return g, data

# ------------------------------------------------------------------------------
# Summary
# ------------------------------------------------------------------------------

# the statistics collected by read_teams() and build_graph()
summary = {}

# summary lines by language, SUMMARY_LANG for print_summary()
SUMMARY_TEXTS = {
    'ru': {
        'none': 'нет',
        'students': 'Всего участников команд: {}',
        'sex': 'Юноши: {} ({:.1f}%) Девушки: {} ({:.1f}%)',
        'no_sex': 'Пол не определен: {}',
        'teams': 'Всего команд (2+ участников): {}',
        'events': 'Всего мероприятий: {}',
        'groups': 'Распределение команд по группам мероприятий:',
        'groups_onti': 'НТО: {}',
        'groups_pb': 'Практики будущего: {}',
        'groups_rest': 'Другие мероприятия: {}',
        'sizes': 'Распределения команд по числу участников [человек: команд]:',
        'sizes_onti': 'Распределение команд НТО по числу участников [человек: команд]:',
        'sizes_pb': 'Распределение команд Практик будущего по числу участников [человек: команд]:',
        'sizes_rest': 'Распределение команд других мероприятий по числу участников [человек: команд]:',
        'matches': 'Команд в графе (сочетаний 2+, которые имеют пересечения по командам): {}',
        'graph': 'Граф:',
        'vertices': 'Вершины (команды): {}',
        'edges': 'Ребра (переходы между командами): {}',
        'no_graph': 'не строился (BUILD_GRAPH = False)',
        'clusters': 'Кластеры: {}',
        'giant': 'Центральный кластер:',
        'giant_vertices': 'вершины: {}',
        'giant_edges': 'переходы: {}',
        'giant_students': 'Участников в центральном кластере: {}',
        'no_clusters': 'Кластеры: не считались (CALCULATE_CLUSTERS = False)',
        'paths': 'Сочетаний 2+ человека, которые:',
        'mixed_paths': '- участвовали в ОНТИ/НТО и чем-то еще: {}',
        'onti_only': '- участвовали только в ОНТИ/НТО (переход между профилями, отбор-финал): {}',
        'events_34': '- участвовали вместе в 3-4 мероприятиях: {}',
        'events_5plus': '- участвовали вместе в 5 и более мероприятиях: {}',
        'pb_only': '- участвовали только в Практиках будущего: {}',
        'onti_plus_pb': '- участвовали в ОНТИ/НТО и Практиках будущего, начав с ОНТИ/НТО: {}',
        'pb_plus_onti': '- участвовали в ОНТИ/НТО и Практиках будущего, начав не с ОНТИ/НТО: {}',
        'double_onti': '- дошли вместе до финалов ОНТИ/НТО в двух и более сезонах: {}',
        'formal_final': '- дошли до финала ОНТИ/НТО в автоматически сформированной команде: {}',
        'matches_sizes': 'Сочетаний по числу человек [человек: команд]:',
        'matches_events': 'Сочетаний по числу мероприятий [мероприятий: команд]:',
        'matches_3plus': 'Сочетаний из 2+ человек, прошедших вместе 3 и более мероприятий [человек: команд]:',
        'matches_onti': 'только в ОНТИ/НТО [человек: команд]:',
        'matches_pb': 'только в Практиках будущего [человек: команд]:',
        'matches_onti_plus_pb': 'в ОНТИ/НТО и Практиках будущего, начав с ОНТИ/НТО [человек: команд]:',
        'matches_pb_plus_onti': 'в ОНТИ/НТО и Практиках будущего, начав не с ОНТИ/НТО [человек: команд]:',
        'matches_3_in_4': 'Сочетаний из 3+ человек, прошедших вместе 4 и более мероприятий [человек: команд]:',
        'matches_3_in_4_regs': 'из них с участниками из 2+ регионов [человек: команд]:',
        'regions': ('Команды из одного региона', 'Команды из разных регионов',
                    'Команды с неполными данными о регионах', 'Команды без данных о регионах'),
        'with_regions': 'Участников с известным регионом: {}',
        'github': 'Команды в GitHub:',
        'github_once': 'GitHub у одного из участников: {}',
        'github_all': 'GitHub у всех участников: {}',
        'github_students': 'Участников с аккаунтом GitHub: {}'
    },
    'en': {
        'none': 'none',
        'students': 'Team participants: {}',
        'sex': 'Male: {} ({:.1f}%) Female: {} ({:.1f}%)',
        'no_sex': 'Sex unknown: {}',
        'teams': 'Teams (2+ participants): {}',
        'events': 'Events: {}',
        'groups': 'Teams by event group:',
        'groups_onti': 'NTO: {}',
        'groups_pb': 'Future Practices: {}',
        'groups_rest': 'Other events: {}',
        'sizes': 'Teams by size [participants: teams]:',
        'sizes_onti': 'NTO teams by size [participants: teams]:',
        'sizes_pb': 'Future Practices teams by size [participants: teams]:',
        'sizes_rest': 'Other event teams by size [participants: teams]:',
        'matches': 'Groups in the graph (2+ people shared by several teams): {}',
        'graph': 'Graph:',
        'vertices': 'Vertices (teams): {}',
        'edges': 'Edges (transitions between teams): {}',
        'no_graph': 'not built (BUILD_GRAPH = False)',
        'clusters': 'Clusters: {}',
        'giant': 'Giant cluster:',
        'giant_vertices': 'vertices: {}',
        'giant_edges': 'transitions: {}',
        'giant_students': 'Participants in the giant cluster: {}',
        'no_clusters': 'Clusters: not calculated (CALCULATE_CLUSTERS = False)',
        'paths': 'Groups of 2+ people who:',
        'mixed_paths': '- took part in NTO and something else: {}',
        'onti_only': '- took part only in NTO (between profiles, selection to final): {}',
        'events_34': '- took part together in 3-4 events: {}',
        'events_5plus': '- took part together in 5 or more events: {}',
        'pb_only': '- took part only in Future Practices: {}',
        'onti_plus_pb': '- took part in NTO and Future Practices, starting with NTO: {}',
        'pb_plus_onti': '- took part in NTO and Future Practices, not starting with NTO: {}',
        'double_onti': '- reached NTO finals together in two or more seasons: {}',
        'formal_final': '- reached an NTO final in an automatically formed team: {}',
        'matches_sizes': 'Groups by people [people: groups]:',
        'matches_events': 'Groups by events [events: groups]:',
        'matches_3plus': 'Groups of 2+ people with 3 or more events together [people: groups]:',
        'matches_onti': 'only in NTO [people: groups]:',
        'matches_pb': 'only in Future Practices [people: groups]:',
        'matches_onti_plus_pb': 'in NTO and Future Practices, starting with NTO [people: groups]:',
        'matches_pb_plus_onti': 'in NTO and Future Practices, not starting with NTO [people: groups]:',
        'matches_3_in_4': 'Groups of 3+ people with 4 or more events together [people: groups]:',
        'matches_3_in_4_regs': 'of them with participants from 2+ regions [people: groups]:',
        'regions': ('Teams from one region', 'Teams from different regions',
                    'Teams with partial region data', 'Teams without region data'),
        'with_regions': 'Participants with a known region: {}',
        'github': 'Teams on GitHub:',
        'github_once': 'GitHub of at least one participant: {}',
        'github_all': 'GitHub of all participants: {}',
        'github_students': 'Participants with a GitHub account: {}'
    }
}

def summary_dist(lines, title, dist, text):
    lines.append(title)
    if len(dist) == 0:
        lines.append(text['none'])
    for num in sorted(dist.keys(), reverse=True):
        lines.append('{}: {}'.format(num, dist[num]))
    lines.append('')

def summary_percent(num, total):
    return int(100.0 * float(num) / float(total)) if total > 0 else 0

def summary_lines(lang=None):
    s = summary
    t = SUMMARY_TEXTS[lang or SUMMARY_LANG]
    teams = s['teams']
    lines = []
    lines.append(t['students'].format(s['students']))
    if s['have_sex'] > 0:
        female = 100.0 * s['female'] / s['have_sex']
        lines.append(t['sex'].format(s['have_sex'] - s['female'], 100.0 - female, s['female'], female))
    lines.append(t['no_sex'].format(s['students'] - s['have_sex']))
    lines.append(t['teams'].format(teams))
    lines.append(t['events'].format(s['events']))
    lines.append('')

    lines.append(t['groups'])
    lines.append(t['groups_onti'].format(s['types'][0]))
    lines.append(t['groups_pb'].format(s['types'][1]))
    lines.append(t['groups_rest'].format(s['types'][2]))
    lines.append('')

    sizes, sizes_onti, sizes_pb, sizes_rest = s['sizes']
    summary_dist(lines, t['sizes'], sizes, t)
    summary_dist(lines, t['sizes_onti'], sizes_onti, t)
    summary_dist(lines, t['sizes_pb'], sizes_pb, t)
    summary_dist(lines, t['sizes_rest'], sizes_rest, t)

    lines.append(t['matches'].format(s['matches']))
    lines.append(t['graph'])
    if 'graph' in s:
        lines.append(t['vertices'].format(s['graph'][0]))
        lines.append(t['edges'].format(s['graph'][1]))
    else:
        lines.append(t['no_graph'])
    if 'clusters' in s:
        lines.append(t['clusters'].format(s['clusters'][0]))
        lines.append(t['giant'])
        lines.append(t['giant_vertices'].format(s['clusters'][1]))
        lines.append(t['giant_edges'].format(s['clusters'][2]))
        lines.append(t['giant_students'].format(s['clusters'][3]))
    elif 'graph' in s:
        lines.append(t['no_clusters'])
    lines.append('')

    lines.append(t['paths'])
    for key in ('mixed_paths', 'onti_only', 'events_34', 'events_5plus', 'pb_only',
                'onti_plus_pb', 'pb_plus_onti', 'double_onti', 'formal_final'):
        lines.append(t[key].format(s[key]))
    lines.append('')

    for key in ('matches_sizes', 'matches_events', 'matches_3plus', 'matches_onti', 'matches_pb',
                'matches_onti_plus_pb', 'matches_pb_plus_onti', 'matches_3_in_4',
                'matches_3_in_4_regs'):
        summary_dist(lines, t[key], s[key], t)

    for title, num in zip(t['regions'], s['regions']):
        lines.append('{}: {} ({}%)'.format(title, num, summary_percent(num, teams)))
    lines.append(t['with_regions'].format(s['with_regions']))
    lines.append('')

    if 'github' in s:
        lines.append(t['github'])
        lines.append(t['github_once'].format(s['github'][1]))
        lines.append(t['github_all'].format(s['github'][2]))
        lines.append(t['github_students'].format(s['github'][0]))

    while lines and lines[-1] == '':
        lines.pop()
    return lines

def print_summary():
    print('\n'.join(summary_lines()))

def plot_graph(g, filenames):
    visual_style = {}
    # Set bbox and margin
    visual_style["bbox"] = (PICTURE_SIZE, PICTURE_SIZE)
    visual_style["margin"] = 15
    visual_style["edge_curved"] = False
    visual_style["edge_width"] = [1 + 4 * (w - 1) for w in g.es['weight']]
    visual_style["vertex_size"] = [20 + 5 * (s - 2) for s in g.vs['size']]
    debug('building fruchterman reingold layout...')
    visual_style["layout"] = g.layout_fruchterman_reingold(grid="nogrid")

    for filename in filenames:
        debug('plotting {}...'.format(filename))
        igraph.plot(g, filename, **visual_style)

def read_inputs():
    r = read_regions(REGIONS_FILE)
    s = read_sex(SEX_FILE)
    c = read_colors(COLORS_FILE)
    if USE_GITHUB:
        g = read_githubs(GITHUBS_FILE)
    else:
        g = set([])
    a = read_autoteams(AUTOTEAMS_FILE)
    return r, g, s, c, a

if __name__ == '__main__':

    init_teams()
    debug()
    debug('1. reading teams data...')
    r, g, s, c, a = read_inputs()
    debug()
    
    if ALL_REGIONS:
        debug('2. building reg team graphs...')
        for i in range(99):
            reg = i + 1
            FILTER_REGIONS = [reg]
            t, ti, e, et = read_teams(r, g, s, c)
            num_t = len(t)
            debug('--------------------------------------------------------------------------------')
            debug('reg {}: teams {}'.format(reg, num_t))
            if num_t == 0:
                continue
            PICTURE_SIZE = region_picture_size(num_t)
            graph, _ = build_graph(t, ti, e, r, et, a)
            if graph.ecount() == 0:
                continue
            if BUILD_GRAPH and PLOT_GRAPH:
                targets = []
                if SAVE_SVG:
                    targets.append(RESULT_REGS_SVG.format(reg))
                if SAVE_PNG:
                    targets.append(RESULT_REGS_PNG.format(reg))
                if len(targets) > 0:
                    plot_graph(graph, targets)
    else:
        t, ti, e, et = read_teams(r, g, s, c)
        debug('2. building team graph...')
        graph, data = build_graph(t, ti, e, r, et, a)
        if PRINT_SUMMARY:
            debug()
            print_summary()
        debug()
        debug('3. saving results...')
        if SAVE_CSV:
            save_csv(RESULT_CSV, data['csv'])
            save_csv(RESULT_TEAMS_CSV, data['teams_csv'])
            #save_csv(RESULT_CSV, data['results'])
            #save_csv(RESULT_TEAMS_CSV, data['teams'])
        if BUILD_GRAPH and PLOT_GRAPH:
            targets = []
            if SAVE_SVG:
                targets.append(RESULT_SVG)
            if SAVE_PNG:
                targets.append(RESULT_PNG)
            if len(targets) > 0:
                plot_graph(graph, targets)
