"""Turn the raw data in data/trades.json into a list of trades per season.

Current season: ESPN's league activity feed (exact, every team).
Earlier seasons: ESPN no longer serves their feed, so trades are rebuilt from weekly
rosters: two teams swapping players with each other between one week and the next.
"""
import datetime, json, os
from collections import defaultdict

PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'trades.json')
d = json.load(open(PATH))


def week_one_tuesday(year):
    labor_day = next(datetime.date(year, 9, day) for day in range(1, 8) if datetime.date(year, 9, day).weekday() == 0)
    return labor_day + datetime.timedelta(days=1)


def owners(season, w):
    m = {}
    for tm, rows in season['rosters'].get(str(w), {}).items():
        for r in rows:
            m[r[0]] = int(tm)
    return m


for y, s in d['seasons'].items():
    trades = []
    feed = s.get('feed') or []
    if feed:
        start = week_one_tuesday(int(y))
        for t in feed:
            items = [{'playerId': m['targetId'], 'from': m['from'], 'to': m['to']}
                     for m in t['msgs'] if m.get('messageTypeId') == 244 and m.get('from') is not None and m.get('to') is not None]
            if not items:
                continue
            # ESPN dates are UTC milliseconds; NFL weeks run Tuesday to Monday, Eastern time
            day = (datetime.datetime.fromtimestamp(t['date'] / 1000, datetime.timezone.utc) - datetime.timedelta(hours=5)).date()
            week = max(1, (day - start).days // 7 + 1)
            trades.append({'week': week, 'date': day.isoformat(), 'items': items, 'source': 'espn'})
    else:
        for w in range(2, (s.get('lastWeek') or 0) + 1):
            a, b = owners(s, w - 1), owners(s, w)
            pairs = defaultdict(list)
            for pid, t in b.items():
                f = a.get(pid)
                if f is not None and f != t:
                    pairs[tuple(sorted((f, t)))].append({'playerId': pid, 'from': f, 'to': t})
            for items in pairs.values():
                if len({(i['from'], i['to']) for i in items}) == 2:
                    trades.append({'week': w, 'items': items, 'source': 'rosters'})
    trades.sort(key=lambda t: t['week'])
    s['trades'] = trades
    print(y, len(trades), 'trades', '(feed)' if feed else '(rebuilt from rosters)')

with open(PATH, 'w') as f:
    json.dump(d, f, separators=(',', ':'))
