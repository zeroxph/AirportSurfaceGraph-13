"""Compress an 8-connected raster skeleton into a weighted spatial multigraph."""
import numpy as np
from scipy import ndimage
from skimage.morphology import skeletonize
from skimage.measure import approximate_polygon
import networkx as nx


def compress(mask, classes):
    sk=skeletonize(mask)
    degree=ndimage.convolve(sk.astype(np.uint8),np.ones((3,3),np.uint8),mode='constant')-sk
    critical=sk & (degree!=2)
    components,n=ndimage.label(sk,structure=np.ones((3,3)))
    # A pure cycle has no junction/endpoint; retain one explicit anchor.
    for k,window in enumerate(ndimage.find_objects(components),1):
        if window is None: continue
        yy,xx=np.where(components[window]==k)
        yy+=window[0].start; xx+=window[1].start
        if len(yy) and not critical[yy,xx].any(): critical[yy[0],xx[0]]=True
    node_map,count=ndimage.label(critical,structure=np.ones((3,3)))
    nodes=[]; centres={}
    for k,window in enumerate(ndimage.find_objects(node_map),1):
        if window is None: continue
        yy,xx=np.where(node_map[window]==k)
        yy+=window[0].start; xx+=window[1].start
        xy=[float(xx.mean()),float(yy.mean())]
        centres[k]=xy
        labels=sorted(set(classes[yy,xx].astype(int).tolist()))
        nodes.append(dict(id=k,xy=xy,classes=labels,pixel_count=len(xx)))
    h,w=sk.shape
    def neighbours(p):
        y,x=p
        return [(ny,nx) for ny in range(max(0,y-1),min(h,y+2))
                for nx in range(max(0,x-1),min(w,x+2)) if (ny,nx)!=p and sk[ny,nx]]
    def key(a,b): return tuple(sorted((a,b)))
    visited=set(); edges=[]
    for y,x in np.argwhere(critical):
        start=(int(y),int(x)); u=int(node_map[start])
        for nxt in neighbours(start):
            if node_map[nxt]==u or key(start,nxt) in visited: continue
            path=[start,nxt]; visited.add(key(start,nxt))
            while node_map[path[-1]]==0:
                options=[p for p in neighbours(path[-1]) if p!=path[-2]]
                if len(options)!=1: raise RuntimeError('Noncritical skeleton pixel has ambiguous degree')
                nxt=options[0]
                if key(path[-1],nxt) in visited: raise RuntimeError('Repeated chain link')
                visited.add(key(path[-1],nxt)); path.append(nxt)
            v=int(node_map[path[-1]])
            coords=np.array([centres[u]]+[[p[1],p[0]] for p in path]+[centres[v]],float)
            length=float(np.linalg.norm(np.diff(coords,axis=0),axis=1).sum())
            simple=approximate_polygon(coords,tolerance=1.)
            seq=[]
            for p in path:
                c=int(classes[p])
                if not seq or seq[-1]!=c: seq.append(c)
            edges.append(dict(id=len(edges),u=u,v=v,length_m=length,
                              classes=sorted(set(seq)),class_sequence=seq,
                              coordinates=simple.tolist()))
    graph=nx.MultiGraph()
    graph.add_nodes_from(n['id'] for n in nodes)
    for e in edges: graph.add_edge(e['u'],e['v'],weight=e['length_m'])
    stats=dict(nodes=len(nodes),edges=len(edges),components=nx.number_connected_components(graph),
               skeleton_pixels=int(sk.sum()),length_m=float(sum(e['length_m'] for e in edges)),
               isolated_nodes=sum(d==0 for _,d in graph.degree()))
    return dict(coordinates='local pixel xy at 1 metre spacing',directed=False,
                classes={'1':'runway','2':'taxiway'},nodes=nodes,edges=edges,summary=stats)


def selfcheck():
    a=np.zeros((15,15),bool); a[7,2:13]=True
    g=compress(a,a.astype(np.uint8)*2)
    assert len(g['nodes'])==2 and len(g['edges'])==1
    assert abs(g['edges'][0]['length_m']-10)<1e-6
    b=np.zeros((15,15),bool); b[3,3:12]=True; b[11,3:12]=True; b[3:12,3]=True; b[3:12,11]=True
    g=compress(b,b.astype(np.uint8)*2)
    assert g['summary']['components']==1 and g['summary']['edges']>0
    assert all(e['length_m']>0 for e in g['edges'])
    return 'line length and cycle retained'
