# Codex. Python standard-library replay of the reported link order and aggregation.
import csv,math,statistics as st
from pathlib import Path
D=Path(__file__).resolve().parent/'results'
def rows(key):
    with (D/(key+'.csv')).open(encoding='utf-8') as f:return list(csv.DictReader(f))
def check(ok,msg):
    if not ok:raise ValueError(msg)
def select(candidates,ranked,cap):
    def value(c):
        reach=float(c['reach_m'])
        gain=.35*int(c['merge'])+.35*reach/(reach+150)+.30*float(c['detour'])
        return .25*float(c['score'])+.75*gain if ranked else float(c['score'])
    order=sorted(candidates,key=lambda r:int(r['index']))
    if ranked:order.sort(key=lambda r:-value(r))
    fixed=[c for c in order if value(c)>.5]
    if cap is not None:fixed+=sorted((c for c in order if value(c)<=.5),key=lambda r:-value(r))
    selected=[];used=set()
    for c in fixed:
        if cap is not None and len(selected)==cap:break
        ends={(c['class_id'],c[k]) for k in ('u','v')}
        if used&ends:continue
        used.update(ends)
        if int(c['feasible']):selected.append(c['index'])
    return ' '.join(selected)
def main():
    features=rows('features');sel=rows('selections');by=rows('by_airport');systems=rows('benchmark')
    check(len(sel)==96 and len(by)==120 and len(systems)==15,'Incomplete results')
    for r in sel:
        c=[z for z in features if (z['airport'],z['seed'])==(r['airport'],r['seed'])]
        cap=int(r['bridges']) if r['budget']=='equal' else None
        ids=select(c,r['arm']=='ReachRank',cap)
        check(ids==r['indices'] and len(ids.split())==int(r['bridges']),str(r))
    print('96 ordered selections verified across three seeds and two budget policies')
    for y in systems:
        group=[r for r in by if r['method']==y['method']]
        check(len(group)==len({x['airport'] for x in group})==8,'Airport split')
        for k in 'typed_p typed_r typed untyped path cov_f1 cov_path cov_typed seconds'.split():
            check(math.isclose(st.mean(float(z[k]) for z in group),float(y[k]),abs_tol=1e-10),k)
        for k in 'edges junction_ok gap_ok shortcut continuous'.split():
            check(sum(int(z[k]) for z in group)==int(y[k]),k)
        print(f"{y['method']:<19} {float(y['typed']):.5f} {float(y['untyped']):.5f} {float(y['path']):.5f}  {y['gap_ok']}/607")
    for m in rows('three_seeds'):
        group=[r for r in rows('dynamic') if r['arm']==m['method']]
        check(len(group)==3,'Seed count')
        for k in ['path','typed','gap','density']:
            values=[float(x[k]) for x in group]
            check(abs(st.mean(values)-float(m[k]))<1e-10 and abs(st.stdev(values)-float(m[k+'_sd']))<1e-10,k)
    print('120 airport scores and six sets of training-seed statistics verified')
if __name__=='__main__':main()
