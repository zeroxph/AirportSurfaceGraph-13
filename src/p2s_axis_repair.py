"""Automatic typed gap proposals; geometry versus self-supervised RGB evidence.

No reference mask or manual query is read until all proposals/repairs are saved.
Outputs are typed bridge layers, not a mutually exclusive semantic raster.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from skimage.morphology import skeletonize
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from p2s_corridor_probe import linked, region

CONFIG = dict(max_gap_px=240, max_angle_deg=30, max_width_ratio=3,
              min_gap_px=5, boundary_margin_px=12, tangent_trace_px=24,
              evidence_mean_min=.65, evidence_q20_min=.30,
              bridge_radius_cap_px=12, no_FAA_rule_used=True)


def features(rgb):
    x = rgb.astype(np.float32)/255
    return np.concatenate([x, (x.max(2)-x.min(2))[...,None],
                           (2*x[:,:,1]-x[:,:,0]-x[:,:,2])[...,None]],axis=2)


def endpoints(mask):
    skeleton = skeletonize(mask)
    degree = ndimage.convolve(skeleton.astype(np.uint8), np.ones((3,3), np.uint8), mode='constant')-skeleton
    distance = ndimage.distance_transform_edt(mask)
    points = []
    for y,x in np.argwhere(skeleton & (degree == 1)):
        if min(x,y,mask.shape[1]-1-x,mask.shape[0]-1-y) < CONFIG['boundary_margin_px']:
            continue
        trace=[(int(y),int(x))]
        seen=set(trace)
        for _ in range(CONFIG['tangent_trace_px']):
            cy,cx=trace[-1]
            nb=[(ny,nx) for ny in range(max(0,cy-1), min(mask.shape[0],cy+2))
                for nx in range(max(0,cx-1), min(mask.shape[1],cx+2))
                if skeleton[ny,nx] and (ny,nx) not in seen]
            if len(nb)!=1:
                break
            trace.append(nb[0]); seen.add(nb[0])
        if len(trace)<8:
            continue
        interior=np.array(trace[-min(8,len(trace)):], dtype=float)[:,::-1].mean(0)
        vector=np.array([x,y])-interior
        vector/=np.linalg.norm(vector)
        width=float(np.median([distance[ty,tx]*2 for ty,tx in trace[4:]]))
        points.append(dict(xy=[int(x),int(y)],direction=vector.tolist(),width=width))
    return points


def rgb_evidence(rgb,pred,probs):
    feat=features(rgb)
    conf=probs.max(0)>.9
    valid=rgb.sum(2)>0
    fg=np.flatnonzero((np.isin(pred,[1,2,3]) & conf & valid).ravel())
    bg=np.flatnonzero(((pred==0) & conf & valid).ravel())
    if min(len(fg),len(bg))<30:
        return None,dict(status='insufficient_confident_pixels')
    # Fixed evenly spaced samples, no airport labels or reference images.
    fg=fg[np.linspace(0,len(fg)-1,min(2000,len(fg)),dtype=int)]
    bg=bg[np.linspace(0,len(bg)-1,min(2000,len(bg)),dtype=int)]
    idx=np.concatenate([fg,bg])
    model=make_pipeline(StandardScaler(),LogisticRegression(C=1,class_weight='balanced',random_state=0,max_iter=200))
    model.fit(feat.reshape(-1,5)[idx],np.r_[np.ones(len(fg)),np.zeros(len(bg))])
    score=model.predict_proba(feat.reshape(-1,5))[:,1].reshape(pred.shape)
    return score,dict(status='fit_to_confident_frozen_predictions',foreground=len(fg),background=len(bg))


def paint(shape,a,b,radius):
    layer=Image.new('1',(shape[1],shape[0]))
    draw=ImageDraw.Draw(layer)
    draw.line([tuple(a),tuple(b)],fill=1,width=int(2*radius+1))
    return np.array(layer,dtype=bool)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--data',required=True)
    ap.add_argument('--out',required=True)
    ap.add_argument('--queries',required=True,help='evaluation only, read after inference is saved')
    args=ap.parse_args()
    data,out=Path(args.data),Path(args.out)
    out.mkdir(parents=True,exist_ok=False)
    all_records=[]
    for ip in sorted(data.glob('*_input.png')):
        stem=ip.name.removesuffix('_input.png')
        rgb=np.array(Image.open(ip))
        pp=data/(stem+'_prediction.png')
        pred=np.array(Image.open(pp))
        probs=np.load(data/(stem+'_probabilities.npz'))['probabilities'].astype(np.float32)
        score,fit=rgb_evidence(rgb,pred,probs)
        candidates=[]
        all_points={}
        for c in [1,2]:
            points=endpoints(pred==c)
            all_points[str(c)]=points
            for i,a in enumerate(points):
                for j,b in enumerate(points[i+1:],start=i+1):
                    v=np.array(b['xy'],float)-a['xy']; length=float(np.linalg.norm(v))
                    if not CONFIG['min_gap_px'] <= length <= CONFIG['max_gap_px']:
                        continue
                    v/=length
                    alignment=min(float(np.dot(a['direction'],v)),float(np.dot(b['direction'],-v)))
                    if alignment<np.cos(np.deg2rad(CONFIG['max_angle_deg'])):
                        continue
                    if max(a['width'],b['width'])/max(1,min(a['width'],b['width']))>CONFIG['max_width_ratio']:
                        continue
                    axy,bxy=a['xy'],b['xy']
                    # Already continuous inside this candidate's local corridor needs no bridge.
                    corridor=region(pred.shape,axy,bxy,12)
                    if linked(pred==c,corridor,axy,bxy):
                        continue
                    sample=paint(pred.shape,axy,bxy,2)
                    values=score[sample] if score is not None else np.array([0.])
                    mean,q20=float(values.mean()),float(np.quantile(values,.2))
                    candidates.append(dict(class_id=c,endpoint_ids=[i,j],a=axy,b=bxy,length=length,
                                           alignment=alignment,width=min(a['width'],b['width']),
                                           rgb_mean=mean,rgb_q20=q20,
                                           evidence_pass=bool(score is not None and mean>=CONFIG['evidence_mean_min'] and q20>=CONFIG['evidence_q20_min'])))
        candidates.sort(key=lambda v:(v['length'],v['class_id'],v['endpoint_ids']))
        masks={name:{c:(pred==c).copy() for c in [1,2]} for name in ['direct','directional_geometry','rgb_axis']}
        images={name:Image.fromarray(rgb.copy()) for name in ['directional_geometry','rgb_axis']}
        accepted={name:[] for name in images}
        for name in images:
            used=set()
            for k,candidate in enumerate(candidates):
                c=candidate['class_id']; ids={(c,i) for i in candidate['endpoint_ids']}
                if used & ids or (name=='rgb_axis' and not candidate['evidence_pass']):
                    continue
                used |= ids
                radius=max(1,min(CONFIG['bridge_radius_cap_px'],int(candidate['width']/2)))
                layer=paint(pred.shape,candidate['a'],candidate['b'],radius)
                layer &= pred != 4
                masks[name][c] |= layer
                accepted[name].append(k)
                ImageDraw.Draw(images[name]).line([tuple(candidate['a']),tuple(candidate['b'])], fill='magenta',width=3)
            images[name].save(out/(stem+'_'+name+'.jpg'))
        arrays={name+'_c'+str(c):mask for name,items in masks.items() for c,mask in items.items()}
        np.savez_compressed(out/(stem+'_layers.npz'),**arrays)
        rec=dict(tile=stem,prediction_sha256=hashlib.sha256(pp.read_bytes()).hexdigest(),rgb_fit=fit,
                 endpoint_counts={c:len(v) for c,v in all_points.items()},endpoints=all_points,
                 candidates=candidates,accepted_indices=accepted)
        (out/(stem+'_candidates.json')).write_text(json.dumps(rec,indent=2),encoding='utf-8')
        all_records.append(rec)
        print(stem,'candidates',len(candidates),'accepted',{k:len(v) for k,v in accepted.items()},flush=True)
    # Manual queries cannot influence endpoint proposals or evidence thresholds.
    queries=json.loads(Path(args.queries).read_text(encoding='utf-8'))['queries']
    evaluation=[]
    for q in queries:
        layers=np.load(out/(q['tile']+'_layers.npz'))
        shape=layers['direct_c1'].shape
        corridor=region(shape,q['a'],q['b'],12)
        evaluation.append(dict(q,predictions={name:linked(layers[name+'_c'+str(q['class'])],corridor,q['a'],q['b'])
                                              for name in ['direct','directional_geometry','rgb_axis']}))
    counts={m:{'TP':sum(r['connected'] and r['predictions'][m] for r in evaluation),
               'FN':sum(r['connected'] and not r['predictions'][m] for r in evaluation),
               'FP':sum(not r['connected'] and r['predictions'][m] for r in evaluation),
               'TN':sum(not r['connected'] and not r['predictions'][m] for r in evaluation)}
            for m in ['direct','directional_geometry','rgb_axis']}
    summary=dict(config=CONFIG,script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                 tile_count=len(all_records),counts=counts,queries=evaluation,
                 candidate_counts={r['tile']:len(r['candidates']) for r in all_records},
                 accepted_counts={r['tile']:{m:len(v) for m,v in r['accepted_indices'].items()} for r in all_records})
    (out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(counts),flush=True)


if __name__=='__main__':
    main()
