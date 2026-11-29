#!/usr/bin/env python3
"""Rebuilds site/public/asimov1-meshes/*.glb from the Asimov-1 teardown geometry.

Input : public/asimov1-meshes/source/asimov.json + asimov.bin
        (Menlo Research's Asimov 1 simulation model, CERN-OHL-S-2.0, split into parts and quantised)
Output: one meshopt-compressed GLB per link, one named node per part (p<id>), in the link frame.
Needs: numpy, trimesh, and `npx gltfpack`.
This script is the conversion; the licence and notice live next to the output (CERN-OHL-S-2.0, not MIT)."""
import json, os, subprocess, sys, tempfile
import numpy as np, trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'public', 'asimov1-meshes')
model = json.load(open(os.path.join(OUT, 'source', 'asimov.json')))
bin_ = open(os.path.join(OUT, 'source', 'asimov.bin'), 'rb').read()
tris = 0
for link in model['links']:
    sc = trimesh.Scene()
    for p in link['parts']:
        nv, ni = p['nv'], p['ni']
        pos = np.frombuffer(bin_, dtype='<i2', count=nv * 3, offset=p['po']).reshape(-1, 3).astype(np.float64)
        pos = np.clip(pos / 32767.0, -1, 1) * p['s'] + np.array(p['c'])
        idx = np.frombuffer(bin_, dtype='<u4' if p['wide'] else '<u2', count=ni, offset=p['io']).reshape(-1, 3).astype(np.int64)
        if len(idx) == 0:
            continue
        m = trimesh.Trimesh(vertices=pos, faces=idx, process=False)
        sc.add_geometry(m, node_name='p%d' % p['id'], geom_name='p%d' % p['id'])
        tris += len(idx)
    raw = os.path.join(tempfile.gettempdir(), link['name'] + '.glb')
    sc.export(raw)
    dst = os.path.join(OUT, link['name'] + '.glb')
    subprocess.run(['npx', '--yes', 'gltfpack', '-i', raw, '-o', dst, '-cc', '-kn', '-vp', '16', '-vn', '10', '-noq' if False else '-vt', '12'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print('triangles', tris)
