"""Codex | Exploratory paired sensitivity of the two observed Pareto points."""
from pathlib import Path
import json,sys
from check_tables import read,stats
def main():
    d=read('summary_eval8.json')
    sites=d['eval_airports']
    values={}
    for a in sites:
        r=read('rgb/'+a+'.json')['off_raw']
        t=d['per_airport'][a]['toponet_pgr']
        if r['links']!=read('rgb/'+a+'.json')['off_matched']['links']:raise ValueError(a)
        values[a]={'f1':r['typed_f1']-t['f1'],'path':r['path']-t['path']}
    result={'author':'Codex','direction':'Decoupled minus TopoNet+PGR','sites':values,'metrics':{}}
    for k in ('f1','path'):
        q=stats([v[k] for v in values.values()])
        q['leave_one_out']={a:sum(v[k] for b,v in values.items() if b!=a)/(len(sites)-1) for a in sites}
        result['metrics'][k]=q
    print(json.dumps(result['metrics'],indent=2))
    if len(sys.argv)>1:Path(sys.argv[1]).write_text(json.dumps(result,indent=2),encoding='utf-8')
if __name__=='__main__':main()
