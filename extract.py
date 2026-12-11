#!/usr/bin/env python3
"""Pull every number the deck shows out of a Friday pack folder into weeks/<date>/data.json.

Usage:
  python3 extract.py --pack /workspace/friday-pack-2026-11-06-12 \
      --last5k /workspace/li-trim-2026-11-12 --out weeks/2026-11-13/data.json \
      --metricool /workspace/content-performance/data/2026-11-13 --ga4 ga4_raw/2026-11-13

Inputs (same layout every Friday):
  <pack>/summary.json            analysis output (LinkedIn, leads, Hyros books, funnel)
  <pack>/raw/budgets_now/*.json  live LinkedIn campaign budgets (one campaign per file)
  <pack>/raw/zernio_li_extract.json  company-page posts
  <last5k>/last5k.json + last5k_output.txt   last-$5k per campaign (strict + any-Strat)
"""
import argparse, glob, json, os, re

ap = argparse.ArgumentParser()
ap.add_argument('--pack', required=True)
ap.add_argument('--last5k', required=True)
ap.add_argument('--out', required=True)
ap.add_argument('--metricool', help='Metricool day folder (content-performance/data/<Friday>); also writes content.json via content_extract.py')
ap.add_argument('--zernio', help='optional Zernio daily-metrics JSON for the content cross-check')
ap.add_argument('--ga4', help='folder of saved GA4 report JSONs (ga4_raw/<date>, queries in ga4_queries.json); also writes ga4.json via ga4_extract.py')
a = ap.parse_args()

S = json.load(open(os.path.join(a.pack, 'summary.json')))
D = {'window': S['window']}

# ---- spend
D['spend'] = {
    'total': S['total_spend'], 'li': {w: S['li_total'][w]['spend'] for w in ('this', 'prior')},
    'li_rt': S['li_rt_this'], 'li_prosp': S['li_prospecting_this'], 'meta_est': S['meta_est'],
}
D['li_total'] = S['li_total']
D['li_camp'] = {w: sorted(S['li_camp'][w].values(), key=lambda c: -c['spend']) for w in ('this', 'prior')}
D['li_daily'] = S['li_daily']
D['li_camp_daily'] = S['li_camp_daily_this']
D['li_cr'] = {w: sorted([c for c in S['li_cr'][w].values() if c['spend'] >= 5], key=lambda c: -c['spend']) for w in ('this', 'prior')}

# ---- live budgets (files carry a one-line prefix before the JSON)
bud = []
for f in sorted(glob.glob(os.path.join(a.pack, 'raw/budgets_now/*.json'))):
    t = open(f).read()
    n = re.search(r'"name":"([^"]+)","account"', t)
    b = re.search(r'"dailyBudget":\{"currencyCode":"USD","amount":"([\d.]+)"', t)
    st = re.search(r'"status":"([A-Z]+)"', t)
    if n and b:
        bud.append({'name': n.group(1), 'daily': float(b.group(1)), 'status': st.group(1) if st else None})
D['budgets_now'] = bud

# ---- leads, books, funnel
D['leads'] = {w: {k: S['leads'][w][k] for k in ('total', 'by_ch', 'qlead', 'qlead_by_ch', 'li_utm', 'meta_utm', 'by_day') if k in S['leads'][w]} for w in ('this', 'prior')}
D['books'] = {w: {k: S['books'][w].get(k) for k in ('strategy', 'people', 'q', 'unk', 'by_ch', 'by_cr', 'scopes', 'scopes_by_ch', 'scope_list', 'self_booked', 'by_ch_self', 'roster')} for w in ('this', 'prior')}
D['funnel'] = S['funnel']

# ---- content (Zernio)
z = json.load(open(os.path.join(a.pack, 'raw/zernio_li_extract.json')))
P = z['posts']
D['content'] = {'posts': len(P), 'imp': sum(p['imp'] for p in P), 'likes': sum(p['likes'] for p in P),
                'shares': sum(p['shares'] for p in P), 'clicks': sum(p['clicks'] for p in P),
                'list': sorted(P, key=lambda p: p['date'])}

# ---- last $5k
L = json.load(open(os.path.join(a.last5k, 'last5k.json')))
txt = open(os.path.join(a.last5k, 'last5k_output.txt')).read()
alt = {}
for blk in re.split(r'\n## ', txt.split('======== ALT')[1])[1:]:
    head = blk.split('\n')[0]
    m = re.match(r'(.+?) (\d{9}) spend \$(\d+) Strats (\d+) asked (\d+) scopes (\d+)', head)
    if not m: continue
    ads = []
    for line in blk.split('\n')[1:]:
        mm = re.match(r'\s+(\S+)\s+S\s*(\d+) A\s*(\d+) Sc\s*(\d+)\s*(.*)', line)
        if mm:
            ads.append({'ad': mm.group(1), 'strats': int(mm.group(2)), 'asked': int(mm.group(3)), 'scopes': int(mm.group(4)),
                        'who': [re.sub(r' \(Strat.*', '', x).strip() + '.' for x in mm.group(5).split(';') if x.strip()]})
    alt[m.group(2)] = {'strats': int(m.group(4)), 'asked': int(m.group(5)), 'scopes': int(m.group(6)), 'ads': ads}
l5 = []
for k, v in L.items():
    cid = re.search(r'(\d{9})', k).group(1)
    label = k.split(' (')[0]
    ads = [{'ad': x['name'], 'spend': round(x['spend'], 2), 'strats': x['lt'][0], 'asked': x['lt'][1], 'scopes': x['lt'][2],
            'ft_scopes': x['ft'][2]} for x in v['ads'].values()]
    ads.sort(key=lambda x: -x['spend'])
    l5.append({'camp': label, 'id': cid, 'start': v['start'], 'end': v.get('end'), 'spend': round(v['spend'], 2),
               'strict': {'strats': v['tot']['lt'][0], 'asked': v['tot']['lt'][1], 'scopes': v['tot']['lt'][2]},
               'ft_scopes': v['tot']['ft'][2], 'any': alt.get(cid), 'ads': ads})
D['last5k'] = l5

os.makedirs(os.path.dirname(a.out), exist_ok=True)
json.dump(D, open(a.out, 'w'), indent=1)
print('wrote', a.out, 'budgets', [(b['name'], b['daily']) for b in bud])

# ---- content slides (optional): per-platform/per-post metrics + organic leads by source -> content.json
if a.metricool:
    import subprocess, sys
    cmd = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'content_extract.py'), '--metricool', a.metricool,
           '--pack', a.pack, '--out', os.path.join(os.path.dirname(a.out), 'content.json')] + (['--zernio', a.zernio] if a.zernio else [])
    subprocess.run(cmd, check=True)

# ---- GA4 VSL throughput (optional): saved Ryze google_analytics reports -> ga4.json (needs data.json above for Hyros books)
if a.ga4:
    import subprocess, sys
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ga4_extract.py'), '--raw', a.ga4,
                    '--data', a.out, '--out', os.path.join(os.path.dirname(a.out), 'ga4.json')], check=True)

# ---- 2026-12-04: Jake's Nov 30 rule - scrub legacy (old locked Meta account) ad/campaign names from ga4.json (public deck)
if a.ga4:
    import sys as _s
    _s.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from utm_scheme import heat_names, is_legacy_meta
    HEAT = heat_names(a.pack)
    gp = os.path.join(os.path.dirname(a.out), 'ga4.json')
    if HEAT and os.path.exists(gp):
        G = json.load(open(gp))
        G['by_ad'] = [r for r in G.get('by_ad', []) if not (r.get('source') == 'fb_ad' and is_legacy_meta(r.get('ad'), None, HEAT))]
        tr = G.get('tracking', {})
        for k in ('meta_campaign_in_medium', 'meta_campaigns'):
            if k in tr: tr[k] = [c for c in tr[k] if c == 'paid_social' or not is_legacy_meta(c, None, HEAT)]
        json.dump(G, open(gp, 'w'), indent=1)
        print('ga4.json: legacy Meta names scrubbed')

# ---- 2026-12-04: same rule for data.json - drop first-touch mentions of legacy Meta ads (the booking itself is Heat last touch)
import re as _re, sys as _s2
_s2.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from utm_scheme import heat_names as _hn, is_legacy_meta as _il
_H = _hn(a.pack)
if _H:
    _t = open(a.out).read()
    _t2 = _re.sub(r'; first touch Meta ads ([^)"]+)', lambda m_: '' if _il(m_.group(1).strip(), None, _H) else m_.group(0), _t)
    if _t2 != _t:
        open(a.out, 'w').write(_t2); print('data.json: legacy Meta first-touch names scrubbed')
