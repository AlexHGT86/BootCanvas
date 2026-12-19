"""Replay a measured service curve against a different frame table."""
import csv,statistics,sys
from pathlib import Path
from Optimize import inspect,table
from diagnostics.Decode import decode

Q=250000

def windows(folder):
    with (folder/'GDI-Live.io.csv').open() as f:
        reads=[tuple(int(r[k]) for k in ('beginUs','endUs','bytes')) for r in csv.DictReader(f)]
    origin=reads[0][0]
    duration=reads[-1][1]-origin
    rows=[]
    for a in range(origin,origin+duration,Q):
        b=min(a+Q,origin+duration)
        completed=sum(n for x,y,n in reads if a<y<=b)
        estimate=sum(n*max(0,min(y,b)-max(x,a))/max(1,y-x) for x,y,n in reads)
        rows.append(dict(startUs=a-origin,durationUs=b-a,completedBytes=completed,
                         completedMBps=completed/(b-a),modelMBps=estimate/(b-a)))
    return rows

def replay(sizes,fps,work,k,cap,curve,tail,extra=0,overhead=0):
    # Times relative to first payload read. Read service pauses at ring capacity.
    t=written=freed=oldest=0
    release=[]
    holds=[]
    stalls=[]
    period=1000000//fps
    limit=curve[-1]['startUs']+curve[-1]['durationUs']
    for i,n in enumerate(sizes):
        left=n
        while left:
            if written-freed==cap:
                t=max(t,release[oldest])
                freed+=sizes[oldest]
                oldest+=1
            chunk=min(left,cap-written+freed,cap-written%cap)
            written+=chunk
            left-=chunk
            t+=overhead
            while chunk>0:
                if t>=limit:
                    t+=chunk/tail
                    break
                r=curve[int(t//Q)]
                stop=r['startUs']+r['durationUs']
                rate=r['modelMBps']
                if chunk<=(stop-t)*rate:
                    t+=chunk/rate
                    break
                chunk-=(stop-t)*rate
                t=stop
        if not i:
            # No ring blocking before the threshold. Compute gate from a prefix.
            gate=prefix(curve,sum(sizes[:k]),tail) if not overhead else None
            if overhead:
                gate=0
                for size in sizes[:k]:
                    gate=prefix(curve,size,tail,gate+overhead)
            now=due=gate+extra
        if i and t>now:stalls.append(t-now)
        dec,crc,draw=work[i]
        release.append(max(t,now)+dec)
        begin=max(due,release[-1]+crc)
        end=begin+draw
        if i:holds.append(end-now)
        else:first=end
        if not i or begin>due+8000:due=begin
        if draw>8000:due=end
        due+=period
        now=end
    return dict(k=k,startBytes=sum(sizes[:k]),extraMs=extra//1000,firstMs=round(first/1000),
                totalMs=round((now+period)/1000),stalls=len(stalls),waitMs=round(sum(stalls)/1000,2),
                maxMs=round(max(holds)/1000,2),fps=round(len(sizes)*1e6/(now+period-first),2),
                relative=round(100*sum(x<=1.08e6/fps for x in holds)/len(holds),2),
                absolute=round(100*sum(x<=1e6/fps+8000 for x in holds)/len(holds),2))

def prefix(curve,n,tail,t=0):
    for r in curve:
        end=r['startUs']+r['durationUs']
        if end<=t:continue
        rate=r['modelMBps']
        if n<=(end-t)*rate:return t+n/rate
        n-=(end-t)*rate
        t=end
    return t+n/tail

def main(root,ref,dest):
    dest.mkdir()
    h,f,s=inspect(root/'10.gt')
    trials=[]
    for p in sorted(root.glob('full*/GDI-Live.bin')):
        a,rows=decode(p)
        assert a['mode']==5 and a['targetFPS']==f and not a['launcherExit'] and len(rows)==len(s)+1
        trials.append([[r[key+'Duration'] for key in ('decode','crc','draw')] for r in rows[1:]])
    work=[[statistics.median(c) for c in zip(*frame)] for frame in zip(*trials)]
    table(dest/'sizes.csv',[dict(frame=i+1,size=n,decodeUs=d,crcUs=c,drawUs=g) for i,(n,(d,c,g)) in enumerate(zip(s,work))])
    def mean(rs):return sum(r["completedBytes"] for r in rs)/sum(r["durationUs"] for r in rs)
    runs=[]
    for j,m in enumerate(sorted(ref.glob('Login-*/verified')),1):
        curve=windows(m.parent)
        table(dest/f'login{j}.csv',curve)
        print(j,[round(r['modelMBps'],1) for r in curve],mean(curve),mean(curve[-4:]))
        for label,rate,over in [('mean',mean(curve),0),('recent',mean(curve[-4:]),0),('request',mean(curve),500)]:
            for mib in (128,256,512):
                cap=mib<<20
                for k in range(1,len(s)+1):
                    if sum(s[:k])>cap:break
                    runs.append(dict(run=j,model=label,budget=mib,tail=rate,
                        **replay(s,f,work,k,cap,curve,rate,0,over)))
    table(dest/'sweep.csv',runs)
    for mib in (128,256,512):
        ok=[k for k in range(1,len(s)+1) if sum(s[:k])<=mib<<20 and
            all(r['relative']>=90 and r['maxMs']<=100 for r in runs if r['budget']==mib and r['k']==k)]
        print('common',mib,ok[:1])
        if mib==256:chosen=ok[:1]
    effects=[]
    for j,m in enumerate(sorted(ref.glob('Login-*/verified')),1):
        curve=windows(m.parent)
        for k in sorted(set([1, next((i for i in range(1,len(s)+1) if sum(s[:i])>=10733852),len(s))]+chosen)):
            if k>len(s) or sum(s[:k])>256<<20:continue
            for extra in (0,500000,1000000,2000000,3000000):
                effects.append(dict(run=j,**replay(s,f,work,k,256<<20,curve,mean(curve),extra)))
    table(dest/'extra.csv',effects)
    for mib in (128,256,512):
        for label in ('mean','recent','request'):
            group=[r for r in runs if r['budget']==mib and r['model']==label]
            valid=[r for r in group if r['relative']>=90 and r['maxMs']<=100]
            print(mib,label,[next((r['k'] for r in valid if r['run']==i),None) for i in (1,2,3)])
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
