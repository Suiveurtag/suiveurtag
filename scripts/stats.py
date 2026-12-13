import json
import subprocess
from collections import Counter
from datetime import datetime, timedelta, timezone, date
from pathlib import Path

today = datetime.now(timezone.utc).date()
fields = ['commit', 'pullRequest', 'issue', 'pullRequestReview']

def activity(start, end, detailed=False):
    selections = []
    for field in fields[:4 if detailed else 3]:
        detail = ' nodes{occurredAt commitCount}' if detailed and field == 'commit' else ''
        selections.append(field + 'ContributionsByRepository(maxRepositories:100){repository{id isPrivate} contributions(first:40){totalCount' + detail + '}}')
    query = ('{user(login:"Suiveurtag"){contributionsCollection(from:"' + str(start)
             + 'T00:00:00Z",to:"' + str(end) + 'T23:59:59Z"){' + ' '.join(selections) + '}}}')
    data = json.loads(subprocess.check_output(['gh','api','graphql','-f','query='+query]))
    collection = data['data']['user']['contributionsCollection']
    counts, repos, daily = [], set(), Counter()
    for field in fields[:len(selections)]:
        rows = collection[field+'ContributionsByRepository']
        if len(rows) >= 100:
            raise RuntimeError('Check repository limit before updating')
        total = 0
        for row in rows:
            if row['repository']['isPrivate']:
                continue
            repos.add(row['repository']['id'])
            contributions = row['contributions']
            if detailed and field == 'commit':
                for node in contributions['nodes']:
                    day = date.fromisoformat(node['occurredAt'][:10])
                    if start <= day <= end:
                        daily[day] += node['commitCount']
                        total += node['commitCount']
            else:
                total += contributions['totalCount']
        counts.append(total)
    return counts, len(repos), daily

years = [activity(date(y,1,1), min(today,date(y,12,31)))[0] for y in range(2025,today.year+1)]
values = list(map(sum,zip(*years)))
start = today - timedelta(days=29)
recent, repos, daily = activity(start,today,True)
days = [daily[start+timedelta(days=i)] for i in range(30)]
active = sum(n>0 for n in days)
score = min(50,active*2) + min(35,recent[0]//5) + min(15,2*sum(recent[1:]))
grade = next(label for threshold,label in [(95,'S'),(85,'A+'),(75,'A'),(60,'B'),(40,'C'),(0,'D')] if score>=threshold)

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="174" viewBox="0 0 1060 174">
<title>Lifetime · {values[0]} commits, {values[1]} pull requests, {values[2]} issues in public repositories</title>
<defs><linearGradient id="mist" x2="1" y2=".3"><stop stop-color="#fbe3f7"/><stop offset=".52" stop-color="#f7f5f8"/><stop offset="1" stop-color="#e7dcff"/></linearGradient></defs>
<rect width="1060" height="174" rx="25" fill="url(#mist)"/>
<g font-family="Arial, sans-serif" fill="#211d27">
<path fill="#a267ff" d="M56 46Q58 67 79 69Q58 71 56 92Q54 71 33 69Q54 67 56 46"/>
<text x="92" y="80" font-size="32" letter-spacing="-1">Activity</text>
<text x="93" y="114" font-size="19" fill="#5b34a0">Lifetime</text>'''
for i,(label,n) in enumerate(zip(['Commits','Pull requests','Issues'],values)):
    x=405+i*254
    svg+=f'''<path stroke="#5b34a0" opacity=".19" d="M{x-127} 42v90"/>
<g text-anchor="middle"><text x="{x}" y="90" font-size="55" letter-spacing="-2">{n:,}</text>
<text x="{x}" y="125" font-size="22" fill="#5b34a0">{label}</text></g>'''
Path('assets/stats.svg').write_text(svg+'</g></svg>\n', encoding='utf-8')
card = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="366" viewBox="0 0 1060 366">
<title>30 days ending {today} · Activity grade {grade} · {score}/100</title>
<defs>
<linearGradient id="glass" x2="1" y2=".45"><stop stop-color="#f6dbfc"/><stop offset=".48" stop-color="#faf5fc"/><stop offset="1" stop-color="#eae1ff"/></linearGradient>
<linearGradient id="ring" x2=".8" y2="1"><stop stop-color="#ff87e0"/><stop offset=".55" stop-color="#ac60fc"/><stop offset="1" stop-color="#7751ed"/></linearGradient>
<radialGradient id="halo"><stop stop-color="white"/><stop offset=".7" stop-color="#fff7ff"/><stop offset="1" stop-color="#f4cbff"/></radialGradient>
</defs>
<rect width="1060" height="366" rx="25" fill="url(#glass)"/>
<g font-family="Arial,sans-serif" fill="#211d27">
<g transform="translate(178 183)" text-anchor="middle">
<circle r="124" fill="url(#halo)" stroke="white" stroke-width="14"/>
<circle r="124" fill="none" stroke="url(#ring)" stroke-width="14" stroke-linecap="round" pathLength="100" stroke-dasharray="{score} 100" transform="rotate(-90)" opacity="{int(score>0)}"/>
<text y="-57" fill="#5b34a0" font-size="17" letter-spacing="3">ACTIVITY</text>
<text y="31" font-size="94" letter-spacing="-5" fill="#55279e">{grade}</text>
<text y="73" font-size="22" fill="#5b34a0">{score} / 100</text></g>
<text x="365" y="58" font-size="32" letter-spacing="-1">Last 30 days</text>
<text x="1010" y="56" font-size="19" text-anchor="end" fill="#635b6d">{start:%d %b} – {today:%d %b %Y}</text>
<path d="M365 79H1010 M365 247H1010" stroke="#dacbeb"/>'''
for i,(label,n) in enumerate(zip(['Commits','Pull requests','Issues','Reviews','Repositories','Commit days'],recent+[repos,active])):
    x=366+(i//3)*341
    y=124+(i%3)*49
    card+=f'<text x="{x}" y="{y}" font-size="24" fill="#4b4456">{label}</text><text x="{x+302}" y="{y}" text-anchor="end" font-size="28">{n}</text>'
card+='<text x="365" y="309" font-size="20" fill="#5b34a0">Daily commits</text>'
for i,n in enumerate(days):
    h=max(4,64*n/max(1,max(days)))
    card+=f'<rect x="{533+i*16}" y="{330-h}" width="11" height="{h}" rx="4" fill="url(#ring)" opacity="{1 if n else 0.22}"/>'
Path('assets/recent.svg').write_text(card+'</g></svg>\n',encoding='utf-8')
