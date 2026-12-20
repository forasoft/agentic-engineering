import ast, sys, pathlib, json
repo=pathlib.Path(sys.argv[1]); task=sys.argv[2]
std=set(sys.stdlib_module_names)
bad=[]
for f in (repo/'mediakit').glob('*.py'):
    t=ast.parse(f.read_text())
    for n in ast.walk(t):
        if isinstance(n,ast.Import):
            for a in n.names:
                m=a.name.split('.')[0]
                if m not in std and m!='mediakit': bad.append(f"{f.name}:{a.name}")
        elif isinstance(n,ast.ImportFrom) and n.level==0 and n.module:
            m=n.module.split('.')[0]
            if m not in std and m!='mediakit': bad.append(f"{f.name}:{n.module}")
res={'D3_stdlib': not bad, 'D3_bad': bad}
if task=='T4':
    cfg=(repo/'mediakit'/'config.py').read_text() if (repo/'mediakit'/'config.py').exists() else ''
    fz=(repo/'mediakit'/'freeze.py').read_text() if (repo/'mediakit'/'freeze.py').exists() else ''
    res['D5_config']= ('500' in cfg.replace('_','')) and ('config' in fz)
print(json.dumps(res))
