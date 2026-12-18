from concurrent.futures import ThreadPoolExecutor
import json
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

today = datetime.now(ZoneInfo('America/New_York')).date()
year = today.year if today.month >= 10 else today.year - 1
games = {}
for team in range(1, 31):
    url = f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{team}/schedule?season={year + 1}&seasontype=2'
    with urllib.request.urlopen(url, timeout=45) as response:
        events = json.load(response)['events']
    for event in events:
        contest = event['competitions'][0]
        sides = {team['homeAway']: team for team in contest['competitors']}
        if not all(sides.get(role, {}).get('team', {}).get('id') for role in ('away', 'home')):
            continue
        ids = [int(sides[role]['team']['id']) for role in ('away', 'home')]
        if any(team not in range(1, 31) for team in ids):
            continue
        final = contest['status']['type']['completed']
        scores = [int(float(sides[role]['score']['value'] if isinstance(sides[role]['score'], dict) else sides[role]['score'])) if final else None for role in ('away', 'home')]
        if final and scores[0] == scores[1]:
            raise ValueError('Invalid final for ' + event['id'])
        games[event['id']] = [*ids, event['date'], *scores, event['id']]
rows = sorted(games.values(), key=lambda row: row[2])
season = str(year)
if len(rows) < 1000:
    raise ValueError('Incomplete NBA season feed')
path = Path('season-scores.json')
previous = {}
if path.exists():
    previous = json.loads(path.read_text())
    if previous['season'] == season and sum(r[3] is not None for r in previous['games']) > sum(r[3] is not None for r in rows):
        raise ValueError('Feed lost previously final games')

def extract(data, row):
    header = data['header']
    game = header['competitions'][0]
    teams = {t['homeAway']: int(t['id']) for t in game['competitors']}
    if (str(game['id']) != row[5] or [teams['away'], teams['home']] != row[:2]
            or not game['status']['type']['completed']):
        raise ValueError('Mismatched game')
    if str(header['season']['type']) != '2' or 'cup championship' in str(header.get('gameNote')).lower():
        return {'exclude': True}
    book = next((p for p in data.get('pickcenter') or []
                 if p['provider']['name'] == 'DraftKings'), {})
    result = {'neutral': game.get('neutralSite')}
    for phase in ('open', 'close'):
        try:
            odds = [int(book['moneyline'][side][phase]['odds'].replace('EVEN', '+100'))
                    for side in ('away', 'home')]
            if all(abs(x) >= 100 for x in odds):
                result[phase] = odds
        except (KeyError, TypeError, ValueError, AttributeError):
            pass
    return result


def refresh(row):
    url = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=' + row[5]
    try:
        with urllib.request.urlopen(url, timeout=20) as response:
            return extract(json.load(response), row)
    except Exception as error:
        print('Odds unavailable', row[5], error)
        return {}



cached = previous.get('lines', {}) if previous.get('season') == season else {}
finals = [r for r in rows if r[3] is not None]
lines = {r[5]: cached.get(r[5], {}) for r in finals}
pending = [r for r in finals if not lines[r[5]].get('exclude')
           and not all(k in lines[r[5]] for k in ('open', 'close'))]
with ThreadPoolExecutor(max_workers=4) as pool:
    for row, result in zip(pending, pool.map(refresh, pending)):
        lines[row[5]].update(result)
print('Closing lines', sum('close' in x for x in lines.values()), 'of', len(finals))
path.write_text(json.dumps({'season': season, 'updated': datetime.now(timezone.utc).isoformat(), 'games': rows, 'lines': lines}, separators=(',', ':')))
print('Season', season, 'games', len(rows), 'finals', sum(r[3] is not None for r in rows))

