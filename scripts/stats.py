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

colors = ['#ff98db', '#c19aff', '#80e7ff']
labels = ['Commits', 'Pull requests', 'Issues']

motion = """
<style>
@keyframes rise { from { opacity:0; transform:translateY(9px) } }
@keyframes trace { from { stroke-dasharray:0 100 } }
@keyframes grow { from { transform:scaleY(0) } }
@media (prefers-reduced-motion:no-preference) {
  .panel,.item { animation:rise 480ms cubic-bezier(.22,1,.36,1) backwards }
  .ring { animation:trace 950ms cubic-bezier(.3,0,.16,1) 240ms backwards }
  .bar { transform-origin:0 232px; animation:grow 420ms cubic-bezier(.22,1,.36,1) backwards }
}
</style>
"""

def panel(height, title, delay=0):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="{height}" viewBox="0 0 1060 {height}">
<title>{title}</title>{motion}
<defs>
<linearGradient id="night" x2="1" y2=".23">
  <stop stop-color="#44204d"/><stop offset=".29" stop-color="#221630"/>
  <stop offset=".68" stop-color="#19162e"/><stop offset="1" stop-color="#202447"/>
</linearGradient>
<linearGradient id="glow" x2=".95" y2=".75">
  <stop stop-color="#87edff"/><stop offset=".44" stop-color="#ab78ff"/><stop offset="1" stop-color="#ff86dc"/>
</linearGradient>
<radialGradient id="halo">
  <stop stop-color="#271732"/><stop offset=".65" stop-color="#20142e"/>
  <stop offset=".82" stop-color="#7c42b3" stop-opacity=".48"/><stop offset="1" stop-color="#912fac" stop-opacity="0"/>
</radialGradient>
</defs>
<g class="panel" style="animation-delay:{delay}ms">
<rect x=".5" y=".5" width="1059" height="{height-1}" rx="21" fill="url(#night)" stroke="#523664"/>
<g font-family="Arial,sans-serif" fill="#faf5ff">
'''

def save(name, body):
    Path(f'assets/{name}.svg').write_text(body+'</g></g></svg>\n', encoding='utf-8')

svg = panel(100, f'Lifetime · {values[0]} commits, {values[1]} pull requests, {values[2]} issues in public repositories')
svg += '''<path fill="url(#glow)" d="M56 23Q58 48 83 50Q58 52 56 77Q54 52 29 50Q54 48 56 23"/>
<text x="96" y="60" font-size="30" letter-spacing="-1">Lifetime</text>
'''
for i,(label,n) in enumerate(zip(labels,values)):
    x = 393 + 266*i
    svg += f'''<path stroke="#574269" d="M{x-133} 22v56"/>
<g class="item" style="animation-delay:{80+i*65}ms" text-anchor="middle">
<text x="{x}" y="48" font-size="40" font-weight="bold" letter-spacing="-1" fill="{colors[i]}">{n:,}</text>
<text x="{x}" y="79" font-size="21" fill="#e1d6f4">{label}</text></g>
'''
save('lifetime-night', svg)

card = panel(246, f'30 days ending {today} · Activity grade {grade} · {score}/100', delay=135)
card += f'''<g transform="translate(130 123)" text-anchor="middle">
<circle r="117" fill="url(#halo)"/>
<circle r="91" fill="none" stroke="#48355c" stroke-width="10"/>
<circle class="ring" r="91" fill="none" stroke="url(#glow)" stroke-width="10" stroke-linecap="round" pathLength="100" stroke-dasharray="{score} 100" transform="rotate(-90)" opacity="{int(score>0)}"/>
<text y="-42" fill="#efb2e9" font-size="15" letter-spacing="2">ACTIVITY</text>
<text class="item" style="animation-delay:430ms" y="24" font-size="68" font-weight="bold" fill="#fbeaff">{grade}</text>
<text y="55" font-size="19" fill="#dcd1ff">{score} / 100</text></g>
<text x="269" y="39" font-size="27" font-weight="bold" letter-spacing="-.7">Last 30 days</text>
<text x="1023" y="38" font-size="19" text-anchor="end" fill="#c7bbdf">{start:%d %b} – {today:%d %b %Y}</text>
<path d="M269 55H1023 M269 177H1023 M646 70V162" stroke="#493957"/>
'''
for i,(label,n) in enumerate(zip(labels+['Reviews','Repositories','Commit days'],recent+[repos,active])):
    x = 270 + (i//3)*409
    y = 87 + (i%3)*37
    color = colors[i%3]
    card += f'''<g class="item" style="animation-delay:{220+(i%3)*65}ms"><text x="{x}" y="{y}" font-size="22" fill="#e6dcf3">{label}</text>
<text x="{x+344}" y="{y}" font-size="25" font-weight="bold" text-anchor="end" fill="{color}">{n:,}</text></g>
'''
card += '<text x="269" y="218" font-size="20" fill="#cfbfec">Daily commits</text>\n'
peak = max(1,max(days))
for i,n in enumerate(days):
    h = max(4,42*n/peak)
    color = colors[0 if n/peak>.65 else 1 if n/peak>.3 else 2]
    card += f'<rect class="bar" style="animation-delay:{350+i*15}ms" x="{459+i*19}" y="{232-h:.2f}" width="12" height="{h:.2f}" rx="4" fill="{color}" opacity="{1 if n else 0.18}"/>\n'
save('month-night',card)
