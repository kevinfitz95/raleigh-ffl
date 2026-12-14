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
    # trades: ESPN logs transactions per scoring period
    seen = set()
    for w in range(1, max(last, 1) + 2):
        filt = json.dumps({'transactions': {'filterType': {'value': ['TRADE_ACCEPT']}}})
        try:
            data = get(year, f'?view=mTransactions2&scoringPeriodId={w}', {'x-fantasy-filter': filt})
        except urllib.error.HTTPError as e:
            print(year, w, 'transactions HTTP', e.code); continue
        for t in data.get('transactions', []):
            if t.get('type') != 'TRADE_ACCEPT' or t.get('status') != 'EXECUTED' or t['id'] in seen:
                continue
            seen.add(t['id'])
            items = [{'playerId': i.get('playerId'), 'from': i.get('fromTeamId'), 'to': i.get('toTeamId'), 'type': i.get('type')}
                     for i in t.get('items', []) if i.get('type') == 'TRADE']
            season['trades'].append({'id': t['id'], 'week': t.get('scoringPeriodId', w),
                                     'date': t.get('processDate') or t.get('proposedDate'), 'items': items})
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
    print(year, 'trades', len(season['trades']), 'weeks', last)

with open(OUT, 'w') as f:
    json.dump(out, f, separators=(',', ':'))
print('Saved', OUT)
