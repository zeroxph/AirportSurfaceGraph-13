"""Codex | Independent numerical replay of RS v3 tables from per-airport results."""
import argparse,csv,json,math,re
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parent
FIELDS=('precision','recall','f1','path')
COLS=('spatial_precision','spatial_recall','spatial_F1','path_score')
LABELS={'Direct conversion':'direct','Directional geometry':'directional_geometry',
'Straight evidence gate':'semantic_rgb','Count-matched geometry':'geometry_countmatched',
'Corridor recovery':'corridor','Corridor recovery (RGB-routed)':'corridor',
'MC12':'morphological_closing','Morphological closing (12 m)':'morphological_closing',
'PGR':'probability_geodesic','Probability geodesic routing (PGR)':'probability_geodesic',
'TopoNet straight':'toponet_straight','SAM-Road TopoNet (straight)':'toponet_straight',
'TopoNet + PGR':'toponet_pgr','SAM-Road TopoNet + PGR':'toponet_pgr'}
SEED=20261119
DRAWS=100000
def require(ok,what):
    if not ok:raise ValueError(what)
def same(x,y,context):
    require(np.shape(x)==np.shape(y) and np.allclose(x,y,atol=1e-14,rtol=0), (context,x,y))
def read(name):
    return json.loads((ROOT/'data'/name).read_text(encoding='utf-8'))
def records(name):
    with (ROOT/'data'/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def tex(name):
    for line in (ROOT/'tables'/(name+'.tex')).read_text(encoding='utf-8').splitlines():
        if '&' not in line or not re.search(r'&\s*(?:\\textbf\{)?[0-9]',line):continue
        line=re.sub(r'\\textbf\{([^{}]*)\}',r'\1',line)
        yield [cell.strip() for cell in line.split('\\\\')[0].split('&')]
def stats(values,rng=None):
    v=np.array(values,dtype=float)
    rng=np.random.default_rng(SEED) if rng is None else rng
    draws=rng.integers(0,len(v),size=(DRAWS,len(v)))
    p=int(sum(v>0));n=int(sum(v<0));t=len(v)-p-n
    exact=min(1.,2*sum(math.comb(p+n,i) for i in range(min(p,n)+1))/2**(p+n))
    return dict(mean=float(v.mean()),ci95=np.quantile(v[draws].mean(axis=1),[.025,.975]).tolist(),
                positive=p,negative=n,ties=t,exact_p=exact)
def check_old(q,old,label):
    same([q['mean'],*q['ci95'],q['exact_p']],[old['mean'],*old['ci95'],old['exact_two_sided_sign_p']],label)
    require([q[k] for k in ('positive','negative','ties')]==[old[k] for k in ('wins','losses','ties')],label)
def format_scores(v):
    return [f'{v[k]:.4f}' for k in FIELDS]+['---' if v['links'] is None else str(v['links'])]
def aggregate(rows):
    links=[r['links'] for r in rows]
    require(all(v is None for v in links) or all(isinstance(v,int) and v>=0 for v in links),links)
    return {k:float(np.mean([r[k] for r in rows])) for k in FIELDS}|{'links':None if links[0] is None else sum(links)}
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    topo=read('summary_eval8.json');s=read('rs_v3_paired_stats.json');old=read('control_stats.json')
    dev=topo['train_airports'];ev=topo['eval_airports'];all_a=dev+ev
    require(len(dev)==5 and len(ev)==8 and len(set(all_a))==13,'partition')
    require(ev==s['eval_airports']==old['airports'] and s['seed']==SEED and s['bootstrap_draws']==DRAWS,'protocol')
    neural={'toponet_pgr','toponet_straight'};extra={'probability_geodesic','morphological_closing'}
    base=set(LABELS.values())-neural
    values={}
    for filename,airports,methods in [('benchmark_extended.csv',all_a,base),('subsequent_extended.csv',ev,base|neural)]:
        seen=set()
        for r in records(filename):
            a,m=r['airport'],r['method'];key=(a,m)
            require(key not in seen,(filename,'duplicate',key));seen.add(key)
            require(r['split']==('development' if a in dev else 'subsequent_evaluation'),key)
            row={k:float(r[c]) for k,c in zip(FIELDS,COLS)}
            row['links']=int(r['accepted_bridges']) if r['accepted_bridges'] else None
            require(all(0<=row[k]<=1 for k in FIELDS) and (row['links'] is None)==(m=='morphological_closing'),key)
            if key in values:require(values[key]==row,('shared CSV row',key))
            if m in neural:require(topo['per_airport'][a][m]==row,('TopoNet',key))
            values[key]=row
        require(seen=={(a,m) for a in airports for m in methods},filename)
    require(len(values)==107,'coverage')
    means={m:aggregate([values[a,m] for a in ev]) for m in sorted(base|neural)}
    require(set(means)==set(s['means']),'methods')
    for m,v in means.items():
        for ref in [s['means'][m]]+([topo['aggregate_eval8'][m]] if m in neural else []):
            same([v[k] for k in FIELDS],[ref[k] for k in FIELDS],m)
            require(v['links']==ref['total_links'],m)
    checked={}
    for name,airports,methods in [('all_development',dev,base-extra),('all_subsequent',ev,base-extra),
                                 ('extra_airport_results',all_a,extra),('toponet_airports',ev,neural)]:
        rows=list(tex(name));keys=set()
        for a,label,*cells in rows:
            m=LABELS[label];keys.add((a,m))
            require(cells==format_scores(values[a,m]),(name,a,m,cells,format_scores(values[a,m])))
        require(keys=={(a,m) for a in airports for m in methods} and len(keys)==len(rows),name)
        checked[name]=len(rows)
    for name,airports,methods in [('benchmark_extended',ev,base|neural),('development_means',dev,base-extra)]:
        rows=list(tex(name))
        require({LABELS[r[0]] for r in rows}==methods and len(rows)==len(methods),name)
        for label,*cells in rows:
            m=LABELS[label]
            require(cells==format_scores(aggregate([values[a,m] for a in airports])),(name,m,cells))
        checked[name]=len(rows)
    rows=list(tex('airport_final'))
    require(len(rows)==8 and {r[0] for r in rows}==set(ev),'airport_final')
    for a,*cells in rows:
        require(cells==[format(values[a,m][k],'.4f') for k in ('f1','path') for m in ('direct','directional_geometry','corridor')],a)
    checked['airport_final']=len(rows)
    sc={r['airport']:r for r in records('scene_summary.csv')}
    require(set(sc)==set(all_a),'scenes')
    rows=list(tex('resource_scenes'))
    require(len(rows)==14 and {r[0] for r in rows}==set(all_a)|{'Total'},'scene table')
    for a,split,*cells in rows:
        keys=all_a if a=='Total' else [a]
        require(split==('' if a=='Total' else 'Dev.' if a in dev else 'Eval.'),a)
        expect=[format(sum(float(sc[b][k]) for b in keys),fmt) for k,fmt in zip(
            ['tiles','covered_area_km2','reference_nodes','reference_edges','reference_length_km'],['.0f','.2f','.0f','.0f','.2f'])]
        require(cells==expect,(a,cells,expect))
    checked['resource_scenes']=len(rows)
    comparisons={};rng=np.random.default_rng(SEED)
    require(len(s['contrasts'])==8,'contrasts')
    for name,ref in s['contrasts'].items():
        m,b=name.split('_minus_')
        for k in ('f1','path'):
            q=stats([values[a,m][k]-values[a,b][k] for a in ev],rng)
            same([q['mean'],*q['ci95']],[ref[k+'_diff'],*ref[k+'_ci95']],(name,k))
            require(ref[k+'_sign']=={j:q[j] for j in ('positive','negative','exact_p')},(name,k))
            comparisons[name+'_'+k]=q
    for m in ('direct','geometry_countmatched'):
        for k,col in zip(('f1','path'),COLS[2:]):
            d=[values[a,'corridor'][k]-values[a,m][k] for a in ev]
            same(d,old[m][col]['per_airport'],m)
            q=stats(d);check_old(q,old[m][col],m)
            comparisons['corridor_minus_'+m+'_'+k]=q
    rgb={a:read('rgb/'+a+'.json') for a in ev}
    for a,r in rgb.items():
        require(r['airport']==a and r['archived_full_parity'],a)
        require(r['budget']==min(r['on_raw']['links'],r['off_raw']['links'])==r['on_matched']['links']==r['off_matched']['links'],a)
        same([r['on_raw'][k] for k in ('typed_f1','path','links')],[values[a,'corridor'][k] for k in ('f1','path','links')],a)
    ablation={}
    for budget in ('raw','matched'):
        for mode in ('on','off'):
            m=mode+'_'+budget
            ablation[m]=aggregate([{'precision':r[m]['precision']['fraction'],'recall':r[m]['recall']['fraction'],
                           'f1':r[m]['typed_f1'],'path':r[m]['path'],'links':r[m]['links']} for r in rgb.values()])
            require(ablation[m]['links']==old['rgb_ablation'][budget]['links'][mode],m)
        for k,col in [('f1','typed_f1'),('path','path')]:
            d=[r['off_'+budget][col]-r['on_'+budget][col] for r in rgb.values()]
            check_old(stats(-np.array(d)),old['rgb_ablation'][budget][col]['effect'],(budget,k))
            comparisons['decoupled_minus_full_'+budget+'_'+k]=stats(d)
    rows=list(tex('rgb_routing_ablation'))
    require(len(rows)==5,'rgb rows')
    for row,m in zip(rows,ablation):
        v=ablation[m]
        require(row[2:]==[str(v['links']),f"{v['f1']:.4f}",f"{v['path']:.4f}"],(row,m))
    for i,k in enumerate(('f1','path'),3):
        q=comparisons['decoupled_minus_full_matched_'+k]
        require(re.findall(r'[+-]?0\.\d{4}',rows[-1][i])==[format(q['mean'],'+.4f'),*[format(v,'.4f') for v in q['ci95']]],k)
    checked['rgb_routing_ablation']=len(rows)
    complete=means|{'decoupled':ablation['off_raw']}
    frontier=[m for m,v in complete.items() if not any(
        w['f1']>=v['f1'] and w['path']>=v['path'] and (w['f1']>v['f1'] or w['path']>v['path']) for w in complete.values())]
    out=dict(author='Codex',unit='airport',seed=SEED,draws=DRAWS,table_rows=checked,means=means,
             ablation=ablation,contrasts=comparisons,empirical_frontier=frontier)
    if args.out:
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(json.dumps(out,indent=2),encoding='utf-8')
    print('PASS',len(checked),'tables,',sum(checked.values()),'rows,',len(comparisons),'paired effects. Frontier:',frontier)
if __name__=='__main__':main()
