import subprocess, json, csv, collections
rows=[]
def score(run,t):
    out=subprocess.run(['hidden_tests/score.sh',f'runs/{run}_{t}',t],capture_output=True,text=True).stdout.splitlines()
    res={}
    for l in out:
        if l.startswith(('PASSED','FAILED','ERROR')):
            st,name=l.split(' ',1); n=name.split('::')[1]
            res[n]=(st=='PASSED')
        elif l.startswith('{'):
            j=json.loads(l); res['D3_stdlib']=j['D3_stdlib']
            if 'D5_config' in j: res['D5_config']=j['D5_config']
    return res
allr={}
for c in ['M1','M2','M3','N1','N2','N3']:
    for k in range(1,6):
        allr[f'{c}_T{k}']=score(c,f'T{k}')
for c in ['PA1','PA2','PA3','PB1','PB2','PB3']: allr[f'{c}_T3']=score(c,'T3')
for c in ['PA4','PA5','PA6','PB4','PB5','PB6']: allr[f'{c}_T4']=score(c,'T4')
json.dump(allr,open('results.json','w'),indent=1)
def dec(r): return {k:v for k,v in r.items() if k.startswith(('test_D','test_G')) or k in('D3_stdlib','D5_config')}
for cond in ['M','N']:
    tot=viol=0; func_tot=func_pass=0; per=collections.Counter()
    for i in '123':
        for k in range(2,6):
            r=allr[f'{cond}{i}_T{k}']
            # D2 two tests in T3 -> count once
            d=dec(r)
            if 'test_D2_opus16k' in d: d['test_D2_offset_opus16k']=d['test_D2_opus16k'] and d.pop('test_D2_offset_opus16k')
            for n,v in d.items():
                tot+=1
                if not v: viol+=1; per[n.split('_')[1] if n.startswith('test') else n.split('_')[0]]+=1
            for n,v in r.items():
                if n.startswith('test_func'): func_tot+=1; func_pass+=v
    print(cond,'decision checks',tot,'violations',viol,dict(per),'func',func_pass,'/',func_tot)
m=list(csv.DictReader(open('metrics.csv')))
for cond in ['M','N','PA','PB']:
    for t in ['T1','T2','T3','T4','T5']:
        xs=[r for r in m if r['run'].rstrip('0123456789')==cond and r['task']==t]
        if xs: print(cond,t,len(xs),'tok',round(sum(int(x['tokens']) for x in xs)/len(xs)),'tools',round(sum(int(x['tool_uses']) for x in xs)/len(xs),1),'sec',round(sum(int(x['duration_ms']) for x in xs)/len(xs)/1000,1))
