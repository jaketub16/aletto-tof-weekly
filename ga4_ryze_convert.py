#!/usr/bin/env python3
"""2026-12-11: Ryze google_analytics__runRawReport now answers in a compact shape
({"columns":[...],"rows":[[...]],"total_rows":n,"truncated":bool}). Convert it to the GA4 Data API runReport shape
(dimensionHeaders/metricHeaders/rows[dimensionValues,metricValues]) that ga4_extract.py reads. Refuses truncated input.
Usage: python3 ga4_ryze_convert.py --metrics totalUsers,sessions --out out.json in1.txt [in2.txt ...] (multiple inputs = row union)"""
import argparse, json
ap = argparse.ArgumentParser(); ap.add_argument('--metrics', required=True); ap.add_argument('--out', required=True); ap.add_argument('inp', nargs='+')
a = ap.parse_args(); M = a.metrics.split(','); cols = None; rows = []
for f in a.inp:
    t = open(f).read(); i = t.find('{'); d = json.JSONDecoder(strict=False).raw_decode(t[i:])[0]
    assert not d.get('truncated'), f + ' is truncated'
    assert len(d['rows']) == d.get('total_rows', len(d['rows'])), f + ' row count mismatch'
    assert cols is None or cols == d['columns'], 'column mismatch'
    cols = d['columns']; rows += d['rows']
dims = [c for c in cols if c not in M]
out = {'dimensionHeaders': [{'name': c} for c in dims], 'metricHeaders': [{'name': c} for c in M],
       'rows': [{'dimensionValues': [{'value': r[cols.index(c)]} for c in dims], 'metricValues': [{'value': r[cols.index(c)]} for c in M]} for r in rows],
       'rowCount': len(rows), '_source': 'Ryze google_analytics__runRawReport (compact), converted by ga4_ryze_convert.py'}
json.dump(out, open(a.out, 'w'), indent=1); print(a.out, len(rows), 'rows')
