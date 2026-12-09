import json,sys
for f in sys.argv[1:]:
    d=json.load(open(f)); ix={n:i for i,n in enumerate(d['stats'])}
    for k in (5,200,400):
        if k>=len(d['dumps']): continue
        row=d['dumps'][k]
        print(f.split('/')[-1],k,[(int(v[ix['numCycles']] or 0),int(v[ix['quiesceCycles']] or 0),v[ix['idleCycles']]) for v in row[:6]])
