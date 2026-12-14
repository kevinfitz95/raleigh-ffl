"""Save every accepted trade since 2023, plus each team's weekly roster with every
player's points and lineup slot, to data/trades.json. The site grades trades from it:
points each side got from the players it received, from the trade week onward."""
import datetime, json, os, urllib.error, urllib.request

LEAGUE_ID, FIRST = 1650788944, 2023
OUT = os.path.join(os.path.dirname(__file__), '..', 'data', 'trades.json')
headers = {'User-Agent': 'Mozilla/5.0 (raleigh-ffl)', 'Accept': 'application/json',
           'Cookie': f"espn_s2={os.environ['ESPN_S2'].strip()}; SWID={os.environ['ESPN_SWID'].strip()}"}
BENCH, IR = 20, 21


def get(year, query, extra=None):
    url = f'https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{year}/segments/0/leagues/{LEAGUE_ID}' + query
    req = urllib.request.Request(url, headers={**headers, **(extra or {})})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)


today = datetime.date.today()
current = today.year if today.month >= 8 else today.year - 1
out = {'seasons': {}, 'players': {}, 'savedAt': datetime.datetime.now(datetime.timezone.utc).isoformat()}
for year in range(FIRST, current + 1):
    try:
        base = get(year, '?view=mSettings&view=mStatus&view=mMatchupScore&view=mTeam')
    except urllib.error.HTTPError as e:
        print(year, 'HTTP', e.code); continue
    reg = base['settings']['scheduleSettings']['matchupPeriodCount']
    last = max([g['matchupPeriodId'] for g in base['schedule'] if g.get('winner') not in (None, 'UNDECIDED')], default=0)
    season = {'reg': reg, 'lastWeek': last, 'trades': [], 'rosters': {}}
    # trades: the league activity feed (every team's trades; mTransactions2 only returns your own)
    filt = json.dumps({'topics': {'filterType': {'value': ['ACTIVITY_TRANSACTIONS']}, 'limit': 2000,
                       'limitPerMessageSet': {'value': 50}, 'offset': 0,
                       'sortMessageDate': {'sortPriority': 1, 'sortAsc': False},
                       'sortFor': {'sortPriority': 2, 'sortAsc': False},
                       'filterIncludeMessageTypeIds': {'value': [244]}}})
    try:
        feed = get(year, '/communication/?view=kona_league_communication', {'x-fantasy-filter': filt})
    except urllib.error.HTTPError as e:
        print(year, 'feed HTTP', e.code); feed = {}
    season['feed'] = [{'id': t.get('id'), 'date': t.get('date'),
                       'msgs': [{k: m.get(k) for k in ('messageTypeId', 'targetId', 'from', 'to', 'for')} for m in t.get('messages', [])]}
                      for t in feed.get('topics', [])]
    # weekly rosters with each player's points and slot
    for w in range(1, last + 1):
        filt = json.dumps({'schedule': {'filterMatchupPeriodIds': {'value': [w]}}})
        data = get(year, f'?view=mMatchupScore&view=mScoreboard&scoringPeriodId={w}', {'x-fantasy-filter': filt})
        wk = {}
        for g in data.get('schedule', []):
            if g.get('matchupPeriodId') != w:
                continue
            for side in ('home', 'away'):
                tm = g.get(side)
                if not tm:
                    continue
                rows = []
                for e in (tm.get('rosterForCurrentScoringPeriod') or {}).get('entries', []):
                    pe = e.get('playerPoolEntry', {}); p = pe.get('player', {})
                    pid = p.get('id') or e.get('playerId')
                    if pid is None:
                        continue
                    out['players'].setdefault(str(pid), {'name': p.get('fullName'), 'pos': p.get('defaultPositionId')})
                    rows.append([pid, e.get('lineupSlotId'), round(pe.get('appliedStatTotal') or 0, 2)])
                wk[str(tm['teamId'])] = rows
        season['rosters'][str(w)] = wk
    out['seasons'][str(year)] = season
    print(year, 'feed topics', len(season['feed']), 'weeks', last)

with open(OUT, 'w') as f:
    json.dump(out, f, separators=(',', ':'))
print('Saved', OUT)
