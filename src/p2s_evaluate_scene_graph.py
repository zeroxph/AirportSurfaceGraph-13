"""Fixed sampled APLS-style path preservation and typed spatial centreline F1."""
import argparse,json
from pathlib import Path
import networkx as nx
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

CONFIG=dict(densification_m=10,snap_tolerance_m=15,pairs_per_direction=512,
            minimum_source_path_m=100,seed=20261029,not_official_APLS=True)


def dense(path,raster):
    record=json.loads(Path(path).read_text(encoding='utf-8'))
    classes=np.array(Image.open(raster))
    graph=nx.Graph(); positions=[]; types=[]; node_ids={}
    def add(xy,fallback):
        idx=len(positions); positions.append(list(map(float,xy)))
        x,y=np.rint(xy).astype(int); x=int(np.clip(x,0,classes.shape[1]-1)); y=int(np.clip(y,0,classes.shape[0]-1))
        c=int(classes[y,x]); types.append(c if c in [1,2] else fallback)
        graph.add_node(idx); return idx
    for node in record['nodes']:
        node_ids[node['id']]=add(node['xy'],node['classes'][0])
    for edge in record['edges']:
        xy=np.array(edge['coordinates'],float)
        length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
        if length[-1]<=0: continue
        stops=np.arange(CONFIG['densification_m'],length[-1],CONFIG['densification_m'])
        ids=[node_ids[edge['u']]]
        for stop in stops:
            point=[np.interp(stop,length,xy[:,dim]) for dim in [0,1]]
            ids.append(add(point,edge['classes'][0]))
        ids.append(node_ids[edge['v']])
        distances=np.r_[0,stops,length[-1]]
        for a,b,delta in zip(ids[:-1],ids[1:],np.diff(distances)):
            weight=float(delta*edge['length_m']/length[-1])
            if graph.has_edge(a,b): weight=min(weight,graph[a][b]['weight'])
            graph.add_edge(a,b,weight=weight)
    return graph,np.array(positions),np.array(types)


def spatial(source,target):
    _,xy,classes=source; _,other,other_classes=target
    found=0
    for c in [1,2]:
        points=xy[classes==c]; counterpart=other[other_classes==c]
        if not len(points) or not len(counterpart): continue
        distance,_=cKDTree(counterpart).query(points)
        found+=int((distance<=CONFIG['snap_tolerance_m']).sum())
    return dict(matched=found,total=len(xy),fraction=float(found/len(xy)) if len(xy) else None)


def path_score(source,target):
    graph,xy,_=source; prediction,other,_=target
    rng=np.random.default_rng(CONFIG['seed'])
    if len(xy)<2 or len(other)<1: return dict(score=None,pairs=0)
    distances,indices=cKDTree(other).query(xy)
    cache={}; target_cache={}; losses=[]; misses=0; disconnections=0; attempts=0; pairs=[]
    while len(losses)<CONFIG['pairs_per_direction'] and attempts<100000:
        attempts+=1
        a,b=map(int,rng.choice(len(xy),size=2,replace=False))
        if a not in cache: cache[a]=nx.single_source_dijkstra_path_length(graph,a,weight='weight')
        source_length=cache[a].get(b)
        if source_length is None or source_length<CONFIG['minimum_source_path_m']: continue
        pairs.append([a,b,float(source_length)])
        if max(distances[a],distances[b])>CONFIG['snap_tolerance_m']:
            misses+=1; losses.append(1.); continue
        pa,pb=int(indices[a]),int(indices[b])
        if pa not in target_cache: target_cache[pa]=nx.single_source_dijkstra_path_length(prediction,pa,weight='weight')
        target_length=target_cache[pa].get(pb)
        if target_length is None:
            disconnections+=1; losses.append(1.); continue
        losses.append(min(1.,abs(source_length-target_length)/source_length))
    return dict(score=float(1-np.mean(losses)) if losses else None,pairs=len(losses),
                endpoint_misses=misses,target_disconnections=disconnections,
                sampled_source_pairs=pairs)


def harmonic(a,b):
    if a is None or b is None: return None
    return float(2*a*b/(a+b)) if a+b>0 else 0.


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--graphs',required=True); ap.add_argument('--reference-raster',required=True)
    ap.add_argument('--out',required=True)
    args=ap.parse_args(); root=Path(args.graphs)
    out=Path(args.out); assert not out.exists()
    reference=dense(root/'faa_reference_graph.json',args.reference_raster)
    identity=path_score(reference,reference)
    assert identity['score'] is not None and abs(identity['score']-1)<1e-9, 'Reference graph identity metric failed'
    results={}
    for name in ['direct','directional_geometry','semantic_rgb']:
        prediction=dense(root/(name+'_graph.json'),root/(name+'_classes.png'))
        precision=spatial(prediction,reference); recall=spatial(reference,prediction)
        forward=path_score(reference,prediction); backward=path_score(prediction,reference)
        results[name]=dict(centreline_precision=precision,centreline_recall=recall,
            centreline_F1=harmonic(precision['fraction'],recall['fraction']),
            reference_to_prediction=forward,prediction_to_reference=backward,
            bidirectional_path_score=harmonic(forward['score'],backward['score']))
        print(name,'spatialF1',results[name]['centreline_F1'],'path',results[name]['bidirectional_path_score'],flush=True)
    assert len({json.dumps(v['reference_to_prediction']['sampled_source_pairs']) for v in results.values()})==1
    result=dict(config=CONFIG,identity_path_score=identity['score'],same_reference_pairs_all_methods=True,reference='FAA polygon-derived graph',
                path_matching='nearest densified graph node, not exact edge insertion; finite sampled APLS-style score',
                spatial_class_source='native source raster at rounded sample point; edge/node class fallback outside class 1/2',
                metrics=results)
    out.write_text(json.dumps(result,indent=2),encoding='utf-8')


if __name__=='__main__':
    main()
