"""Validate exported artifact integrity, not the truth of FAA geometry."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--resource-root',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True);args=ap.parse_args()
    manifest=json.loads((args.resource_root/'resource_manifest.json').read_text())
    rows=[];files=0;graphs=0;edge_count=0
    for airport in manifest['airports']:
        scene=args.resource_root/'scenes'/airport
        meta=json.loads((scene/'metadata.json').read_text())
        assert digest(scene/'coverage.png')==meta['coverage_sha256']
        for relative,record in meta['source_files'].items():
            path=scene/relative;assert path.stat().st_size==record['bytes'],path
            assert digest(path)==record['sha256'],path
            files+=1
            if relative.endswith('_graph.json') or relative=='reference/surface_graph.json':
                graph=json.loads(path.read_text());ids={n['id'] for n in graph['nodes']}
                assert len(ids)==len(graph['nodes']),path
                for node in graph['nodes']:
                    assert len(node['xy'])==2 and all(math.isfinite(v) for v in node['xy']),path
                for edge in graph['edges']:
                    assert edge['u'] in ids and edge['v'] in ids,path
                    assert math.isfinite(edge['length_m']) and edge['length_m']>0,path
                    assert all(len(p)==2 and all(math.isfinite(v) for v in p) for p in edge['coordinates']),path
                graphs+=1;edge_count+=len(graph['edges'])
        rows.append(dict(airport=airport,source_files=len(meta['source_files']),
                         retained_tiles=meta['coverage']['retained_tiles'],
                         absent_grid_cells=meta['coverage']['missing_grid_cells']))
    result=dict(scenes=len(rows),source_files_verified=files,graphs_verified=graphs,
                edges_checked=edge_count,rows=rows,status='artifact checks passed',
                scope='Source-copy hashes, coverage hashes and graph structure only; no human annotation certification')
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)


if __name__=='__main__':main()
