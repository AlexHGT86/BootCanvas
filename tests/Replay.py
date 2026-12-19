"""Counterfactual model using captured read completion times and per-frame work.
Assumes unchanged service despite overlap. Only valid before ring wrap for gating.
"""
import csv,sys
from pathlib import Path
for num,path in enumerate(sorted(Path(sys.argv[1]).glob('Login-*/GDI-Live.io.csv')),1):
    with path.open() as f:io=list(csv.DictReader(f))
    with path.with_name('GDI-Live.frames.csv').open() as f:frames=list(csv.DictReader(f))[1:]
    assert len(io)==len(frames)==39
    sizes=[int(x['bytes']) for x in io]
    end=[int(x['endUs']) for x in io]
    start=[int(x['beginUs']) for x in io]
    def dynamic():
        for i in range(4,33):
            if sum(sizes[:i])<4000000:continue
            k=i-1
            while sum(sizes[k:i])<4000000:k-=1
            cost=max(1000,(end[i-1]-start[k])*1000000//sum(sizes[k:i]))
            if all(cost*sum(sizes[i:j])//1000000*110//100+150000<=(j-1)*100000 for j in range(i+1,40)):
                return i
        return 39
    for gate in (39,dynamic(),12,14,16,20):
        now=end[gate-1]
        due=now
        draws=[]
        release=[]
        for i,r in enumerate(frames):
            ready=end[i]
            if i>=32:
                ready=max(previous,release[i-32])+end[i]-start[i]
            previous=ready
            release.append(max(now,ready)+int(r['decodeDuration']))
            draw=max(due,release[-1]+int(r['crcDuration']))
            now=draw+int(r['drawDuration'])
            draws.append(now)
            if not i or draw>due+8000:due=draw
            if now-draw>8000:due=now
            due+=100000
        gaps=[b-a for a,b in zip(draws,draws[1:])]
        print(num,gate,sum(sizes[:gate]),round((draws[0]-start[0])/1000),
              round(max(gaps)/1000),round(100*sum(x<=108000 for x in gaps)/38,1))
