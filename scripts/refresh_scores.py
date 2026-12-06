import json
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

today = datetime.now(ZoneInfo('America/New_York')).date()
year = today.year if today.month >= 10 else today.year - 1
start = today.replace(year=year, month=10, day=1)
end = today.replace(year=year + 1, month=6, day=30)
games = {}
while start <= end:
    last = min(start + timedelta(days=6), end)
    dates = f'{start:%Y%m%d}-{last:%Y%m%d}'
    url = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?limit=200&dates=' + dates
    with urllib.request.urlopen(url, timeout=45) as response:
        events = json.load(response)['events']
    for event in events:
        if event['season']['type'] not in (2, 3):
            continue
        contest = event['competitions'][0]
        sides = {team['homeAway']: team for team in contest['competitors']}
        ids = [int(sides[role]['team']['id']) for role in ('away', 'home')]
        if any(team not in range(1, 31) for team in ids):
            continue
        final = contest['status']['type']['completed']
        scores = [int(sides[role]['score']) if final else None for role in ('away', 'home')]
        if final and scores[0] == scores[1]:
            raise ValueError('Invalid final for ' + event['id'])
        games[event['id']] = [*ids, event['date'], *scores]
    start = last + timedelta(days=1)
rows = sorted(games.values(), key=lambda row: row[2])
season = str(year)
if len(rows) < 1000:
    raise ValueError('Incomplete NBA season feed')
path = Path('season-scores.json')
if path.exists():
    previous = json.loads(path.read_text())
    if previous['season'] == season and sum(r[3] is not None for r in previous['games']) > sum(r[3] is not None for r in rows):
        raise ValueError('Feed lost previously final games')
path.write_text(json.dumps({'season': season, 'updated': datetime.now(timezone.utc).isoformat(), 'games': rows}, separators=(',', ':')))
print('Season', season, 'games', len(rows), 'finals', sum(r[3] is not None for r in rows))
