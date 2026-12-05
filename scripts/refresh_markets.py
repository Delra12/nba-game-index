import json
import re
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

endpoint = 'https://gateway.polymarket.us/v1/events'
def request(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'NBA-game-index/1.0'}), timeout=60) as response:
        return json.load(response)

sample = request(endpoint + '/slug/nba-ind-atl-2026-12-03')['event']
series = sample.get('series') or {}
if isinstance(series, list):
    series = series[0] if series else {}
scope = {'seriesId': series['id']} if series.get('id') else {'tagSlug': 'nba'}
catalog = {}
for closed in ('true', 'false'):
    offset = 0
    while True:
        query = dict(scope, closed=closed, limit=50, offset=offset)
        events = request(endpoint + '?' + urllib.parse.urlencode(query))['events']
        if not events:
            break
        for event in events:
            slug = event.get('slug', '')
            if re.fullmatch(r'nba-[a-z0-9]+-[a-z0-9]+-202[67]-\d\d-\d\d', slug):
                catalog[slug] = event.get('startTime') or event.get('gameStartTime') or ''
        offset += len(events)
        if len(events) < 50:
            break
        if offset > 20000:
            raise ValueError('Unexpected pagination')
if len(catalog) < 30:
    raise ValueError('Incomplete NBA catalog: ' + str(len(catalog)))
path = Path('published/markets.json')
previous = json.loads(path.read_text()) if path.exists() else {}
previous.update(catalog)
path.write_text(json.dumps(previous, sort_keys=True))
print('Indexed', len(previous), 'event URLs')
