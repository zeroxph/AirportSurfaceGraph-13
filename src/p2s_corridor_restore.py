"""Registered development prototype using local image-supported least-cost paths."""
import argparse,hashlib,json,sys
from pathlib import Path


def main():
    ap=argparse.ArgumentParser()
    for k in ['freeze','config','data','original','original-evaluation','out','airport']:
        ap.add_argument('--'+k,required=True)
    ap.add_argument('--scope',choices=['development','subsequent'],default='development')
    args=ap.parse_args();root=Path(args.data);original=Path(args.original);out=Path(args.out)
    freeze=Path(args.freeze);cfg=json.loads(Path(args.config).read_text())
    permitted=['KIWA','KLAS','KEWR','KDEN','KPHL'] if args.scope=='development' else ['KCLT','KHOU','KBOS','KDFW','KDCA','KBWI','KTPA','KMSP']
    assert args.airport in permitted
    for f in json.loads((freeze/'freeze_manifest.json').read_text())['files']:
        assert hashlib.sha256((freeze/f['path']).read_bytes()).hexdigest()==f['sha256']
    sys.path.insert(0,str(freeze/'code'))
    import numpy as np
    from scipy import ndimage
    from PIL import Image,ImageDraw
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    from skimage.graph import route_through_array
    from p2s_axis_repair import features,paint
    from p2s_corridor_probe import region
    from p2s_graph import compress
    from p2s_evaluate_scene_graph import dense,spatial,path_score,harmonic,CONFIG
    out.mkdir(parents=True,exist_ok=False)
    rgb=np.asarray(Image.open(root/(args.airport+'_input.png')))
    pred=np.asarray(Image.open(root/(args.airport+'_prediction.png')))
    probs=np.load(root/(args.airport+'_probabilities.npz'))['probabilities']
    confident=(probs.max(0)>.9)&(rgb.sum(2)>0)
    fg=np.flatnonzero((confident & np.isin(pred,[1,2,3])).ravel())
    bg=np.flatnonzero((confident & (pred==0)).ravel())
    fg=fg[np.linspace(0,len(fg)-1,min(2000,len(fg)),dtype=int)]
    bg=bg[np.linspace(0,len(bg)-1,min(2000,len(bg)),dtype=int)]
    samples=rgb.reshape(-1,3)[np.r_[fg,bg]].reshape(-1,1,3)
    model=make_pipeline(StandardScaler(),LogisticRegression(C=1,class_weight='balanced',random_state=0,max_iter=200))
    model.fit(features(samples).reshape(-1,5),np.r_[np.ones(len(fg)),np.zeros(len(bg))])
    runway_nearby=None
    if cfg.get('runway_support_mode')=='observed_elongated_runway_neighbourhood':
        labels,n=ndimage.label(pred==1,structure=np.ones((3,3)))
        observed=np.zeros(pred.shape,bool)
        for label in range(1,n+1):
            yy,xx=np.where(labels==label)
            if len(xx)<cfg['minimum_runway_area_px']:continue
            eigen=np.linalg.eigvalsh(np.cov(np.column_stack([xx,yy]).T))
            if np.sqrt(eigen[-1]/max(eigen[0],1e-8))>=cfg['minimum_runway_elongation']:observed[yy,xx]=True
        runway_nearby=ndimage.distance_transform_edt(~observed)<=cfg['runway_neighbourhood_m'] if observed.any() else np.zeros_like(observed)
    summary=json.loads((original/'summary.json').read_text());candidates=summary['candidates']
    records=[];used=set();accepted=[];paths={}
    for index,c in enumerate(candidates):
        ids={(c['class_id'],i) for i in c['endpoint_ids']}
        if used & ids:
            records.append(dict(index=index,status='endpoint_used'));continue
        halfwidth=max(cfg['corridor_min_halfwidth_m'],min(cfg['corridor_max_halfwidth_m'],
            cfg['corridor_gap_fraction']*c['length']+c['width']/2))
        pad=int(np.ceil(halfwidth))+2;a,b=np.array(c['a']),np.array(c['b'])
        low=np.maximum(np.minimum(a,b)-pad,0);high=np.minimum(np.maximum(a,b)+pad+1,[pred.shape[1],pred.shape[0]])
        x0,y0=map(int,low);x1,y1=map(int,high);aa=a-low;bb=b-low
        local=pred[y0:y1,x0:x1]
        paved=model.predict_proba(features(rgb[y0:y1,x0:x1]).reshape(-1,5))[:,1].reshape(local.shape)
        target=probs[c['class_id'],y0:y1,x0:x1].astype(float)
        conflict=((local==1)&(probs[1,y0:y1,x0:x1]>.9)) if c['class_id']==2 else np.zeros_like(local,bool)
        if c['class_id']==2 and runway_nearby is not None:conflict=runway_nearby[y0:y1,x0:x1]
        cost=1-np.log(np.clip(cfg['appearance_weight']*paved+cfg['target_probability_weight']*target,cfg['support_floor'],1))
        cost+=cfg['conflicting_runway_cost']*conflict
        allowed=region(local.shape,aa,bb,halfwidth)&(local!=4)
        cost[~allowed]=np.inf
        try:
            route,total=route_through_array(cost,tuple(aa[::-1]),tuple(bb[::-1]),fully_connected=True,geometric=True)
            route=np.asarray(route,dtype=int)
        except ValueError:
            records.append(dict(index=index,status='no_feasible_route'));continue
        if not np.isfinite(total):
            records.append(dict(index=index,status='no_feasible_route'));continue
        length=float(np.linalg.norm(np.diff(route,axis=0),axis=1).sum())
        layer=Image.new('1',(local.shape[1],local.shape[0]));draw=ImageDraw.Draw(layer)
        draw.line([tuple(v[::-1]) for v in route],fill=1,width=2*cfg['evidence_stroke_radius_m']+1)
        pixels=np.asarray(layer,dtype=bool);mean=float(paved[pixels].mean());q20=float(np.quantile(paved[pixels],.2))
        overlap=float(conflict[pixels].mean());margin=min(mean-.65,q20-.30)-.35*overlap
        ok=margin>=0 and length/c['length']<=cfg['maximum_path_to_gap_ratio']
        records.append(dict(index=index,status='accepted' if ok else 'rejected',length_m=length,
            path_to_gap_ratio=length/c['length'],paved_mean=mean,paved_q20=q20,conflict_fraction=overlap,
            conflict_support_mode=cfg.get('runway_support_mode','raw_confident_runway'),
            margin=margin,window_xyxy=[x0,y0,x1,y1],route_xy=(route[:,::-1]+low).tolist()))
        if ok:accepted.append(index);used|=ids;paths[index]=(route[:,::-1]+low).tolist()
    (out/'route_records.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
    print(args.airport,'proposals',len(candidates),'accepted',len(accepted),flush=True)
    k=len(accepted);geom=summary['accepted_indices']['directional_geometry']
    policies=dict(corridor=accepted)
    if k<=len(geom):policies['geometry_countmatched']=geom[:k]
    for method,indices in policies.items():
        classes=pred.copy();image=Image.fromarray(rgb);draw=ImageDraw.Draw(image)
        for index in indices:
            c=candidates[index];points=paths[index] if method=='corridor' else [c['a'],c['b']]
            radius=max(1,min(12,int(c['width']/2)));xy=np.array(points)
            low=np.maximum(xy.min(0)-radius-1,0);high=np.minimum(xy.max(0)+radius+2,[pred.shape[1],pred.shape[0]])
            x0,y0=map(int,low);x1,y1=map(int,high);local=classes[y0:y1,x0:x1]
            layer=Image.new('1',(local.shape[1],local.shape[0]))
            ImageDraw.Draw(layer).line([tuple(v) for v in xy-low],fill=1,width=2*radius+1)
            mask=np.asarray(layer,dtype=bool)&(pred[y0:y1,x0:x1]!=4)
            if c['class_id']==2:mask &= pred[y0:y1,x0:x1]!=1
            local[mask]=c['class_id'];draw.line([tuple(v) for v in points],fill='magenta',width=4)
        graph=compress(np.isin(classes,[1,2]),classes)
        (out/(method+'_graph.json')).write_text(json.dumps(graph),encoding='utf-8')
        Image.fromarray(classes).save(out/(method+'_classes.png'))
        for edge in graph['edges']:
            draw.line([tuple(v) for v in edge['coordinates']],fill='red' if edge['classes']==[1] else 'cyan',width=2)
        image.thumbnail((1800,1800));image.save(out/(method+'_overlay.jpg'))
    reference=dense(original/'faa_reference_graph.json',root/(args.airport+'_reference.png'))
    prior=json.loads(Path(args.original_evaluation).read_text());metrics={}
    for method in policies:
        prediction=dense(out/(method+'_graph.json'),out/(method+'_classes.png'))
        p=spatial(prediction,reference);r=spatial(reference,prediction)
        f=path_score(reference,prediction);b=path_score(prediction,reference)
        assert f['sampled_source_pairs']==prior['metrics']['direct']['reference_to_prediction']['sampled_source_pairs']
        metrics[method]=dict(centreline_precision=p,centreline_recall=r,centreline_F1=harmonic(p['fraction'],r['fraction']),
            reference_to_prediction=f,prediction_to_reference=b,bidirectional_path_score=harmonic(f['score'],b['score']))
        print(method,'F1',metrics[method]['centreline_F1'],'path',metrics[method]['bidirectional_path_score'],flush=True)
    result=dict(airport=args.airport,config=cfg,evaluation_config=CONFIG,accepted_indices=policies,metrics=metrics,
        matched_count_available=k<=len(geom),source_summary_sha256=hashlib.sha256((original/'summary.json').read_bytes()).hexdigest(),
        config_sha256=hashlib.sha256(Path(args.config).read_bytes()).hexdigest(),development_only=args.scope=='development',
        evaluation_scope=args.scope)
    (out/'corridor_evaluation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print('complete',args.airport,flush=True)


if __name__=='__main__':main()
