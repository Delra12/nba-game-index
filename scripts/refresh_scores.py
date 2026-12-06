import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

base = 'https://cdn.nba.com/static/json/staticData/'
request = urllib.request.Request(base + 'scheduleLeagueV2_1.json', headers={'User-Agent': 'NBA-Game-Index/1.0'})
with urllib.request.urlopen(request, timeout=45) as response:
    league = json.load(response)['leagueSchedule']

# NBA franchise IDs in the same order as the site's team picker.
ids = [3737, 3738, 3740, 3741, 3739, 3742, 3743, 3765, 3744, 3745, 3754, 3746, 3747, 3748, 3749, 3750, 3751, 3752, 3753, 3755, 3756, 3757, 3758, 3759, 3760, 3762, 3764, 3761, 3763, 3766]
teams = {1610610000 + suffix: index for index, suffix in enumerate(ids, 1)}
rows = []
for day in league['gameDates']:
    for game in day['games']:
        if game['gameId'][:3] not in {'002', '004', '005', '006'}:
            continue
        sides = [game['awayTeam'], game['homeTeam']]
        if any(side['teamId'] not in teams for side in sides):
            continue
        when = game['gameDateTimeUTC']
        final = game['gameStatus'] == 3
        scores = [int(side['score']) if final else None for side in sides]
        if final and (min(scores) < 0 or scores[0] == scores[1]):
            raise ValueError('Invalid final for ' + game['gameId'])
        rows.append([*(teams[s['teamId']] for s in sides), when, *scores])
if len(rows) < 1000 or not any(row[3] is not None for row in rows):
    raise ValueError('Incomplete NBA season feed')
path = Path('season-scores.json')
season = league['seasonYear']
if path.exists():
    previous = json.loads(path.read_text())
    if previous['season'] == season and sum(r[3] is not None for r in previous['games']) > sum(r[3] is not None for r in rows):
        raise ValueError('Feed lost previously final games')
path.write_text(json.dumps({'season': season, 'updated': datetime.now(timezone.utc).isoformat(), 'games': rows}, separators=(',', ':')))
print('Season', season, 'games', len(rows), 'finals', sum(r[3] is not None for r in rows))
