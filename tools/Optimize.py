"""GT04 offline scheduling. All times are microseconds, bandwidth decimal MB/s."""
from pathlib import Path
import csv,hashlib,itertools,json,statistics,struct,sys,zlib

def inspect(path):
    with path.open('rb') as f:
        header=f.read(1024)
        if header[:4]==b'GT05':
            header+=f.read(3072)
            if len(header)!=4096:raise ValueError('short GT05')
    if len(header)<1024:raise ValueError('incomplete GT04 header')
    magic,fps,count,slots=struct.unpack_from('<4I',header)
    if magic not in (0x34305447,0x35305447) or not 1<=fps<=30 or count!=slots+1 or not 2<=slots<=(120 if len(header)==4096 else 49):
        raise ValueError('GT04 header')
    sizes=[]
    pos=len(header)
    for i in range(1,count):
        offset,n,raw,crc,packed=struct.unpack_from('<5I',header,16+20*i)
        if offset!=pos or not 0<n<=2*raw or raw!=2560*1440*3 or packed!=1:
            raise ValueError('block')
        sizes.append(n)
        pos+=n
    if pos!=path.stat().st_size:raise ValueError('length')
    return header,fps,sizes

def profile(header,fps,start,capacity,meta,full=False):
    data=json.dumps(meta,sort_keys=True,separators=(',',':')).encode()
    if len(data)>32768:raise ValueError('metadata exceeds engine profile limit')
    record=struct.pack('<10I',0x31504342,zlib.crc32(header),fps,2560,1440,start,capacity,
                       int(full),len(data),zlib.crc32(data))
    return record+struct.pack('<I',zlib.crc32(record))+data

def table(path,rows):
    with path.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)

def simulate(sizes,fps,service,work,k,budget):
    # FIFO release occurs immediately after decode, before CRC and presentation.
    if not 1<=k<=len(sizes) or max(max(sizes),sum(sizes[:k]))>budget:
        raise ValueError('infeasible byte budget')
    if len(service)!=len(sizes) or len(work)!=len(sizes):
        raise ValueError('trace length mismatch')
    period=1000000//fps
    now=reader=used=oldest=0
    release=[]
    holds=[]
    stalls=[]
    for i,(size,delay,(decode,crc,draw)) in enumerate(zip(sizes,service,work)):
        # Split service at byte capacity, as the worker may read a prefix
        # while waiting for the oldest frame to be released.
        done=0
        while done<size:
            if used==budget:
                reader=max(reader,release[oldest])
                used-=sizes[oldest]
                oldest+=1
            take=min(budget-used,size-done)
            reader+=(done+take)*delay//size-done*delay//size
            done+=take
            used+=take
        if i==0:
            # Present immediately once the byte threshold is reached.
            now=sum(service[:k])
            due=now
        if i and reader>now:stalls.append(reader-now)
        released=max(reader,now)+decode
        release.append(released)
        begin=max(due,released+crc)
        end=begin+draw
        if i:holds.append(end-now)
        else:first=end
        if not i or begin>due+8000:due=begin
        if draw>8000:due=end
        due+=period
        now=end
    return dict(frames=k,startBytes=sum(sizes[:k]),firstUs=first,totalUs=now+period,
                underflows=len(stalls),stallUs=sum(stalls),maxStallUs=max(stalls,default=0),
                longestUs=max(holds,default=0),onTime=round(100*sum(x<=period+8000 for x in holds)/max(1,len(holds)),2),
                fps=round(len(sizes)*1e6/(now+period-first),3))

def scenarios(sizes,archive,raw):
    sums=list(itertools.accumulate(sizes))
    def fixed(rate):return [round(n/rate) for n in sizes]
    cases={'ideal':[0]*len(sizes)}
    for rate in (40,20,15,10):cases[str(rate)]=fixed(rate)
    def clock(n):
        block=8000000
        return sum(min(block,n-p)/(40,10,40)[p//block%3] for p in range(0,n,block))
    cases['variable']=[round(clock(x)-clock(x-n)) for x,n in zip(sums,sizes)]
    for pct in (25,50,75):
        v=fixed(40)
        v[next(i for i,x in enumerate(sums) if x*100>=pct*sums[-1])]+=650000
        cases['pause'+str(pct)]=v
    if archive:cases['5A-mean-approx']=fixed(128174741/2767000)
    measured=[]
    if archive:
        for j,d in enumerate(sorted(archive.glob('BootCanvas-5B-*/Baseline-*')),1):
            h=json.loads((d/'summary.json').read_text())
            cases['5A-'+str(j)+'-avg']=fixed(h['MBps'])
        for phase in ('5B','5C','5C3'):
            j=0
            for d in sorted(archive.glob('BootCanvas-'+phase+'-*/Login-*')):
                if phase=='5C3' and not (d/'verified').exists():continue
                with (d/'GDI-Live.bin').open('rb') as trace:
                    trace.seek(3904)
                    version=int.from_bytes(trace.read(4),'little')
                if version!={'5B':6,'5C':8,'5C3':10}[phase]:
                    print('Skipping incompatible trace',d.name,phase,version)
                    continue
                j+=1
                h=json.loads((d/'summary.json').read_text())
                label=phase+'-'+str(j)
                if (d/'GDI-Live.io.csv').exists():
                    with (d/'GDI-Live.io.csv').open() as f:io=list(csv.DictReader(f))
                    if [int(x['bytes']) for x in io]==sizes:
                        cases[label]=[int(x['endUs'])-int(x['beginUs']) for x in io]
                    else:cases[label+'-avg']=fixed(h['MBps'])
                else:cases[label+'-avg']=fixed(h['MBps'])
                if h['loadedBytes']==sums[-1]+1024:
                    with (d/'GDI-Live.frames.csv').open() as f:
                        rows=list(csv.DictReader(f))[1:]
                    if len(rows)==len(sizes):measured.append([[int(x[k+'Duration']) for k in ('decode','crc','draw')] for x in rows])
    if raw:
        with raw.open() as f:rows=list(csv.DictReader(f))[1:]
        rates=[int(x['ioDuration'])/int(x['bytes']) for x in rows if x['ioDuration'] and int(x['bytes'])]
        if rates:cases['legacy-raw-extrapolated']=[round(s*rates[min(i,len(rates)-1)]) for i,s in enumerate(sizes)]
    return cases,measured

def optimize(path,dest,archive=None,raw=None,workfile=None,reference=None):
    header,fps,sizes=inspect(path)
    cases,measured=scenarios(sizes,archive,raw)
    if reference:
        if fps!=10 or archive or workfile or raw:
            raise ValueError('Use baseline traces only with the original 10 fps container')
        settings=json.loads((reference/'baseline.json').read_text())
        with path.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=settings['files']['10.gt']:
                raise ValueError('Reference container mismatch')
        for j,mark in enumerate(sorted(reference.glob('Login-*/verified')),1):
            with (mark.parent/'GDI-Live.io.csv').open() as f:
                reads=list(csv.DictReader(f))
            if [int(r['bytes']) for r in reads]!=sizes:raise ValueError('Reference sizes')
            cases['D1-10-'+str(j)]=[int(r['endUs'])-int(r['beginUs']) for r in reads]
            with (mark.parent/'GDI-Live.frames.csv').open() as f:
                measured.append([[int(r[k+'Duration']) for k in ('decode','crc','draw')] for r in list(csv.DictReader(f))[1:]])
    if workfile:
        with workfile.open() as f:
            measured=[[[int(x[k+'Duration']) for k in ('decode','crc','draw')] for x in list(csv.DictReader(f))[1:]]]
    if not measured or any(len(m)!=len(sizes) for m in measured):raise ValueError('Supply matching measured work CSV')
    work=[[round(statistics.median(col)) for col in zip(*frame)] for frame in zip(*measured)]
    dest.mkdir()
    table(dest/'frames.csv',[dict(frame=i+1,size=s,needBytes=n,dueUs=round(i*1e6/fps),decodeUs=w[0],crcUs=w[1],drawUs=w[2])
                             for i,(s,n,w) in enumerate(zip(sizes,itertools.accumulate(sizes),work))])
    (dest/'delays.json').write_text(json.dumps(cases))
    rows=[]
    budgets=sorted(set(min(m<<20,sum(sizes)) for m in (128,256,512)))
    for cap in budgets:
        for name,service in cases.items():
            for k in range(1,len(sizes)+1):
                if sum(sizes[:k])>cap:break
                rows.append(dict(case=name,capacity=cap,**simulate(sizes,fps,service,work,k,cap)))
    table(dest/'matrix.csv',rows)
    def good(r):
        return r['onTime']>=90 and r['longestUs']<=max(400000,1000000//fps+8000) and r['totalUs']<20000000
    def score(r):
        return (not good(r), max(0,90-r['onTime']),max(0,r['longestUs']-400000),r['firstUs'],r['totalUs'],r['longestUs'],r['frames'])
    winners={n:min((r for r in rows if r['case']==n and r['frames']<len(sizes)),key=score) for n in cases}
    table(dest/'best.csv',list(winners.values()))
    core=['ideal','40','20','15']
    def rank(key):
        group=[r for r in rows if (r['capacity'],r['frames'])==key and r['case'] in core]
        return (sum(not good(r) for r in group),sum(max(0,90-r['onTime']) for r in group),
                max(max(0,r['longestUs']-400000) for r in group),sum(r['firstUs'] for r in group),
                sum(r['totalUs'] for r in group),max(r['longestUs'] for r in group),-key[0])
    keys={(r['capacity'],r['frames']) for r in rows if r['frames']<len(sizes)}
    best=sorted(keys,key=rank)[:3]
    with path.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    for pos,(cap,k) in enumerate(best):
        group=[r for r in rows if (r['capacity'],r['frames'])==(cap,k)]
        meta=dict(sha256=sha,fps=fps,width=2560,height=1440,startBytes=sum(sizes[:k]),capacityBytes=cap,
                  nominalDurationUs=round(len(sizes)*1e6/fps),expected=group,primary=core)
        (dest/('candidate%d.json'%pos)).write_text(json.dumps(meta,indent=2))
        (dest/('candidate%d.bcp'%pos)).write_bytes(profile(header,fps,meta['startBytes'],cap,meta))
        print(k,cap,rank((cap,k)))
    for n,r in winners.items():print(n,r['frames'],r['startBytes'],r['onTime'],r['longestUs'])

def reference(path,dest):
    header,fps,sizes=inspect(path)
    total=sum(sizes)
    if total>512<<20:raise ValueError('full reference exceeds memory limit')
    with path.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    with dest.open('xb') as f:
        f.write(profile(header,fps,total,total,dict(diagnostic=True,sha256=sha),True))

if __name__=='__main__':
    if sys.argv[1:2]==['--reference']:reference(*map(Path,sys.argv[2:]))
    else:optimize(*(Path(x) if x!='-' else None for x in sys.argv[1:]))
