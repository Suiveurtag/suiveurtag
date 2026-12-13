import json
import re
import subprocess
from datetime import datetime, timedelta, timezone, date
from pathlib import Path
from urllib.request import Request, urlopen

today = datetime.now(timezone.utc).date()
start = today - timedelta(days=6)
first_day = date(2025, 1, 7)

def calendar_year(year):
    last = min(today, date(year, 12, 31))
    url = f'https://github.com/users/Suiveurtag/contributions?from={year}-01-01&to={last}'
    with urlopen(Request(url, headers={'Accept-Language': 'en-US'}), timeout=30) as response:
        html = response.read().decode()
    # GitHub orders cells by weekday. Match each tooltip by ID, never by position.
    dates = {}
    for cell in re.findall(r'<td\b[^>]*data-date="[^>]+>', html):
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', cell))
        dates[attrs['id']] = date.fromisoformat(attrs['data-date'])
    counts = {}
    for key, value in re.findall(r'<tool-tip\b[^>]*\bfor="([^"]+)"[^>]*>\s*(No|[\d,]+) contributions? on', html):
        if key in dates:
            counts[dates[key]] = 0 if value == 'No' else int(value.replace(',', ''))
    day = max(first_day, date(year,1,1))
    result = {}
    while day <= last:
        if day not in counts:
            raise ValueError(f'Incomplete public calendar on {day}')
        result[day] = counts[day]
        day += timedelta(days=1)
    return result

def public_details(first, last, weekly=False):
    fields = ['pullRequest', 'issue']
    if weekly:
        fields += ['pullRequestReview', 'commit']
    keys = [field+'ContributionsByRepository' for field in fields]
    selections = ' '.join(key+'(maxRepositories:100){repository{id isPrivate} contributions(first:1){totalCount}}' for key in keys)
    query = ('{user(login:"Suiveurtag"){contributionsCollection(from:"' + str(first)
             + 'T00:00:00Z",to:"' + str(last) + 'T23:59:59Z"){' + selections + '}}}')
    data = json.loads(subprocess.check_output(['gh','api','graphql','-f','query='+query]))
    collection = data['data']['user']['contributionsCollection']
    counts, repos = [], set()
    for key in keys:
        rows = collection[key]
        if len(rows) >= 100:
            raise RuntimeError('Check repository limit before updating')
        public = [r for r in rows if not r['repository']['isPrivate']]
        repos.update(r['repository']['id'] for r in public)
        counts.append(sum(r['contributions']['totalCount'] for r in public))
    return counts[:3], len(repos)

years = range(first_day.year, today.year+1)
daily = {}
for year in years:
    daily.update(calendar_year(year))
days = [daily[start+timedelta(days=i)] for i in range(7)]
active = sum(n>0 for n in days)
cursor = today if daily[today] else today - timedelta(days=1)
streak = 0
while daily.get(cursor):
    streak += 1
    cursor -= timedelta(days=1)
score = round(50*active/7) + min(50,sum(days))

annual = [public_details(date(y,1,1), min(today,date(y,12,31)))[0] for y in years]
values = [sum(daily.values()), *map(sum, zip(*annual))]
details, repos = public_details(start,today,True)
recent = [sum(days), *details]
grade = next(label for threshold,label in [(95,'S'),(85,'A+'),(75,'A'),(60,'B'),(40,'C'),(0,'D')] if score>=threshold)

colors = ['#ff98db', '#c19aff', '#80e7ff']
labels = ['Contributions', 'Pull requests', 'Issues']

icons = [
    '<path d="M2 12h5l3-9 4 18 3-9h5"/>',
    '<circle cx="6" cy="5" r="2.4"/><circle cx="6" cy="19" r="2.4"/><circle cx="18" cy="19" r="2.4"/><path d="M6 8v8M18 16V9q0-4-4-4h-2m3-3-3 3 3 3"/>',
    '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="2" fill="currentColor"/>',
    '<path d="M3 4h18v13H9l-6 4zM8 10l3 3 5-6"/>',
    '<path d="M20 3H7q-3 0-3 3v13q0-3 3-3h13zM4 19q0 2 3 2h13v-5M9 7h6"/>',
    '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18m-13 5 3 3 5-5"/>',
]

def icon(i,x,y,color):
    return f'<g transform="translate({x} {y})" color="{color}" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">{icons[i]}</g>'

motion = """
<style>
@keyframes rise { from { opacity:0; transform:translateY(9px) } }
@keyframes trace { from { stroke-dasharray:0 100 } }
@media (prefers-reduced-motion:no-preference) {
  .panel,.item { animation:rise 480ms cubic-bezier(.22,1,.36,1) backwards }
  .ring { animation:trace 950ms cubic-bezier(.3,0,.16,1) 240ms backwards }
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

svg = panel(100, f'Lifetime · {values[0]} calendar contributions, {values[1]} pull requests, {values[2]} issues in public repositories')
svg += '''<path fill="url(#glow)" d="M56 23Q58 48 83 50Q58 52 56 77Q54 52 29 50Q54 48 56 23"/>
<text x="96" y="60" font-size="30" letter-spacing="-1">Lifetime</text>
'''
for i,(label,n) in enumerate(zip(labels,values)):
    x = 393 + 266*i
    svg += f'''<path stroke="#574269" d="M{x-133} 22v56"/>
<g class="item" style="animation-delay:{80+i*65}ms" text-anchor="middle">
<text x="{x}" y="48" font-size="40" font-weight="bold" letter-spacing="-1" fill="{colors[i]}">{n:,}</text>
{icon(i,x-[78,73,43][i],59,colors[i])}
<text x="{x+16}" y="79" font-size="21" fill="#e1d6f4">{label}</text></g>
'''
save('lifetime-night', svg)

card = panel(313, f'7 days ending {today} · {recent[0]} contributions · {streak}-day streak · Activity grade {grade} · {score}/100', delay=135)
card += f'''<g transform="translate(130 98) scale(.85)" text-anchor="middle">
<circle r="117" fill="url(#halo)"/>
<circle r="91" fill="none" stroke="#48355c" stroke-width="10"/>
<circle class="ring" r="91" fill="none" stroke="url(#glow)" stroke-width="10" stroke-linecap="round" pathLength="100" stroke-dasharray="{score} 100" transform="rotate(-90)" opacity="{int(score>0)}"/>
<text y="-42" fill="#efb2e9" font-size="15" letter-spacing="2">ACTIVITY</text>
<text class="item" style="animation-delay:430ms" y="24" font-size="68" font-weight="bold" fill="#fbeaff">{grade}</text>
<text y="55" font-size="19" fill="#dcd1ff">{score} / 100</text></g>
<text x="269" y="39" font-size="27" font-weight="bold" letter-spacing="-.7">Last 7 days</text>
<text x="1023" y="38" font-size="19" text-anchor="end" fill="#c7bbdf">{start:%d %b} – {today:%d %b %Y}</text>
<path d="M269 55H1023 M646 70V174" stroke="#493957"/>
'''
for i,(label,n) in enumerate(zip(labels+['Reviews','Repositories','Active days'],recent+[repos,active])):
    x = 270 + (i//3)*409
    y = 89 + (i%3)*41
    color = colors[i%3]
    card += f'''<g class="item" style="animation-delay:{220+(i%3)*65}ms">{icon(i,x,y-20,color)}<text x="{x+34}" y="{y}" font-size="22" fill="#e6dcf3">{label}</text>
<text x="{x+344}" y="{y}" font-size="25" font-weight="bold" text-anchor="end" fill="{color}">{n:,}</text></g>
'''

def day_center(index):
    return 542 + 76*index

def streak_strip(count, days):
    end = 6 if days[-1] else 5
    first = max(0, end-count+1)
    size = min(74, 170//len(str(count)))
    body = '''<defs>
<linearGradient id="warm"><stop stop-color="#63233d"/><stop offset=".46" stop-color="#37192f"/><stop offset="1" stop-color="#291c3b"/></linearGradient>
<linearGradient id="fire" x2=".2" y2="1"><stop stop-color="#fff28a"/><stop offset=".46" stop-color="#ffab31"/><stop offset="1" stop-color="#ff525d"/></linearGradient>
<radialGradient id="heat"><stop stop-color="#ff7535" stop-opacity=".65"/><stop offset="1" stop-color="#ff5135" stop-opacity="0"/></radialGradient>
</defs>
<style>
@keyframes flicker {
  25% {transform:scale(.96,1.05) skewX(3deg)}
  60% {transform:scale(1.05,.94) skewX(-4deg)}
  85% {transform:scale(.98,1.03) skewX(1deg)}
}
@keyframes pop {from{opacity:0;transform:scale(.48)} 65%{transform:scale(1.12)}}
@keyframes ember {0%,100%{opacity:0} 35%{opacity:1} 95%,100%{transform:translate(6px,-28px);opacity:0}}
@media(prefers-reduced-motion:no-preference){
 .flame{transform-origin:0 40px;animation:flicker 1.65s ease-in-out infinite}
 .ember{animation:ember 1.8s ease-out infinite}
 .badge{animation:pop .42s ease-out backwards}
}
</style>
<rect x="14" y="249" width="1032" height="104" rx="18" fill="url(#warm)" stroke="#87405b"/>
<g transform="translate(85 302)">'''
    if count:
        body += '''<ellipse rx="74" ry="51" fill="url(#heat)"/>
<g class="flame">
<path fill="url(#fire)" d="M-5-42C-1-25-24-20-19-3Q-27-6-27-16C-49 14-27 40 0 40C29 40 42 13 27-12Q27-3 19 0C24-21 6-37-5-42Z"/>
<path fill="#fff394" d="M1-9C-2 3-17 8-16 21C-14 40 15 42 17 20Q18 14 13 7L10 15Q10 1 1-9"/>
<path fill="#fffde1" d="M1 12Q-15 32 0 33Q14 32 1 12"/></g>
<circle class="ember" cx="-37" cy="-6" r="3" fill="#ffb238"/>
<circle class="ember" style="animation-delay:-.8s" cx="30" cy="-14" r="2.8" fill="#ffeb80"/>
<circle class="ember" style="animation-delay:-1.3s" cx="-19" cy="-19" r="2" fill="#fffacc"/>'''
    else:
        body += '<path fill="#997692" d="M0-38C0-16-30-10-30 9A30 30 0 0 0 30 9Q30-19 0-38"/>'
    body += f'''</g>
<g transform="translate(204 302)" text-anchor="middle">
<g class="badge" style="animation-delay:.45s"><text y="{size*.35}" font-size="{size}" font-weight="900" fill="#ffcb68">{count}</text></g></g>
<text x="284" y="299" font-size="28" font-weight="bold" fill="#ffddab">Day streak</text>
<text x="285" y="327" font-size="18" fill="#ffc2be">Contributions / day</text>
<path d="M488 268v66" stroke="#794057"/>'''
    for i, n in enumerate(days):
        current = first <= i <= end
        x = day_center(i)
        color = 'url(#fire)' if current else '#ae8aea' if n else '#534059'
        if current and i > first:
            body += f'<path d="M{x-55} 289h34" stroke="#ff9760" stroke-width="5"/>'
        body += f'<g transform="translate({x} 289)"><g class="badge" style="animation-delay:{540+95*i}ms">'
        if i == 6:
            body += '<circle r="25" fill="none" stroke="#ffcf86" stroke-width="2"/>'
        body += f'<circle r="21" fill="{color}"/>'
        ink = '#30132c' if n else '#e1cce3'
        font = min(23, 55//len(str(n)))
        body += f'<text y="{font*.35}" font-size="{font}" font-weight="bold" text-anchor="middle" fill="{ink}">{n}</text>'
        day = start + timedelta(days=i)
        body += f'</g><text y="47" text-anchor="middle" font-size="18" fill="#ffe1ce">{day:%a}</text></g>'
    return body

save('week-night', card + '<g transform="translate(0 -53)">' + streak_strip(streak, days) + '</g>')
