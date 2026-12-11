#!/usr/bin/env python3
"""Builds the three small data files the Asimov-1 page reads.
  asimov1-rig.json     part boxes in link frames + the joint tree (from the teardown data)
  asimov1-plates.json  print-bed planner results for three bed sizes
  asimov1-policies.json  the 7+1 field policies
Reads asimov-1-tech/ (this repo). No meshes are copied: boxes and joint origins only."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
A1 = os.path.join(REPO, 'asimov-1-tech')
OUT = os.path.join(HERE, '..', 'src', 'data')
sys.path.insert(0, os.path.join(A1, 'tools'))
import importlib.util
spec = importlib.util.spec_from_file_location('planner', os.path.join(A1, 'tools', '12_print_bed_planner.py'))
planner = importlib.util.module_from_spec(spec); spec.loader.exec_module(planner)

model = json.load(open(os.path.join(A1, 'site/assets/teardown/models/asimov.json')))
idx = {l['name']: i for i, l in enumerate(model['links'])}
links = []
for l in model['links']:
    j = l['joint']
    links.append({
        'n': l['name'], 'label': l['label'], 'asm': l['assembly'], 'mass': round(l['mass'], 3),
        'parent': idx[j['parent']] if j else -1,
        'xyz': [round(v, 5) for v in j['xyz']] if j else [0, 0, 0],
        'rpy': [round(v, 5) for v in j['rpy']] if j else [0, 0, 0],
        'axis': j['axis'] if j else None, 'lo': j['lower'] if j else None, 'hi': j['upper'] if j else None,
        'parts': [[p['id'], *[round(v, 5) for v in p['c']], *p['size'], 1 if p['hw'] else 0, p['finish'][0]] for p in l['parts']],
    })
json.dump({'links': links, 'note': 'Boxes are part bounding boxes in each link frame (mm sizes, metre positions). Not part shapes.'}, open(os.path.join(OUT, 'asimov1-rig.json'), 'w'), separators=(',', ':'))

parts = planner.load_parts()
size = {p['id']: p['size_mm'] for p in parts}
beds = {}
for b in (220, 256, 300):
    r = planner.plan(parts, (b, b, b))
    assert all(planner.check_plates(v, (b, b, b)) for v in r['_plates'].values())
    beds[str(b)] = {
        'fit': r['printable_fit'], 'hardware': r['hardware_skipped'], 'plates': r['plates_total'],
        'perAsm': r['plates_per_assembly'],
        'tooBig': [[i, *size[i]] for i in r['too_big']],
        'asm': {a: [[[pid, round(x, 1), round(y, 1), round(w, 1), round(d, 1)] for pid, x, y, w, d in pl] for pl in v] for a, v in r['_plates'].items()},
    }
json.dump({'beds': beds, 'model': 'ESTIMATE from sim-mesh bounding boxes; not real print geometry. Source: asimov-1-tech/tools/12_print_bed_planner.py'}, open(os.path.join(OUT, 'asimov1-plates.json'), 'w'), separators=(',', ':'))

pol = json.load(open(os.path.join(A1, 'data', 'policies.json')))
json.dump({'attribution': pol['attribution'], 'laws': pol['governor']['laws'], 'note': pol['governor']['note'], 'verdicts': pol['governor']['verdicts'],
           'policies': [{k: p[k] for k in ('id', 'name', 'slug', 'status', 'summary', 'tool')} for p in pol['policies']]}, open(os.path.join(OUT, 'asimov1-policies.json'), 'w'), indent=1)
print('ok', {k: (v['fit'], v['plates'], len(v['tooBig'])) for k, v in beds.items()})
