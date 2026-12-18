from pathlib import Path
import struct,csv,sys,re,statistics,math
def decode(path):
    path=Path(path)
    buf=path.read_bytes()
    assert len(buf) in (4096,8192,12288,16384)
    modern=len(buf)==16384
    shift=4352 if modern else 0
    fps,count,index=struct.unpack_from('<3I',buf,15024) if modern else (10,40,1024)
    if modern and not fps:fps,count,index=10,40,1024
    header=dict(zip('pid ready openStart openEnd headerStart headerEnd finalWait waitDone returned result destroyStart destroyEnd summary exiting exitCode overhead'.split(),struct.unpack_from('<16I',buf)))
    names='number due ioStart ioEnd bytes crcStart crcEnd waitStart waitEnd drawStart drawEnd actual cumulative completed decodeStart decodeEnd'.split()
    header.update(targetFPS=fps,expectedRows=count)
    rows=[]
    for i in range(128 if modern else 60):
        r=dict(zip(names,struct.unpack_from('<16I',buf,64+64*i)))
        if not any(r.values()):break
        assert r['number']==i
        for key in ('io','crc','wait','draw','decode'):
            a,b=r[key+'Start'],r[key+'End']
            r[key+'Duration']=b-a if a and b else ''
        r['late']=max(0,r['drawStart']-r['due']) if i and r['drawStart'] and r['due'] else ''
        r['nominal']=round(1e6*i/fps)
        r['interval']=r['actual']-rows[-1]['actual'] if i and r['actual'] else ''
        rows.append(r)
    if not header['returned']:header['result']=''
    if not header['exiting']:header['exitCode']=''
    version,start,end,total,reads,peak=struct.unpack_from('<6I',buf,shift+3904)
    if version in (5,6,7,8,9,10,11):
        header.update(loadedBytes=total,readCalls=reads,peakKiB=peak or '')
        if end>start:
            header.update(preloadUs=end-start,MBps=round(total/(end-start),3))
    if rows:
        header['blackUs']=rows[0]['actual']
    if len(rows)>1 and rows[1]['completed']:
        first=rows[1]['actual']
        header.update(firstUs=first,blackWaitUs=first-rows[0]['actual'])
        if len(rows)==count and rows[-1]['completed'] and header['waitDone']>first:
            duration=header['waitDone']-first
            header.update(animationUs=duration,fps=round((count-1)*1e6/duration,3))
            gaps=sorted(r['interval'] for r in rows[2:])
            header.update(meanUs=statistics.mean(gaps),minUs=gaps[0],maxUs=gaps[-1],
                          stdUs=statistics.pstdev(gaps),p95Us=gaps[math.ceil(.95*len(gaps))-1],
                          p99Us=gaps[math.ceil(.99*len(gaps))-1],lateFrames=sum(r['late']>8000 for r in rows[1:]))
            if version in (6,7,8,9,10,11):
                cpu=struct.unpack_from('<I',buf,shift+3928)[0]
                header.update(cpuUs=cpu,cpuPercentOneCore=round(cpu*100/duration,3))
    if version in (7,8,9,10,11):
        capacity,minimum,initial,initialBytes,gate,profile,fallback,mode=struct.unpack_from('<8I',buf,shift+3932)
        header.update(capacity=capacity,minimum=minimum,initialFrames=initial,initialBytes=initialBytes,
                      gateUs=gate,profile=profile,fallback=fallback,mode=mode)
        if end>start:
            header['MBps']=round((initialBytes+index)/(end-start),3)
        if version>=8 and len(buf)>=12288:
            cost,decision=struct.unpack_from('<2I',buf,shift+3964+208*32)
            header.update(decisionUs=decision,estimateMBps=round(1e6/cost,3) if cost else None,
                          fallbackReason='unsafe forecast at capacity' if fallback else '')
        if version==9:
            keys='requestedClass actualClass classError workerRequest workerActual workerError observeMB reservePct marginMs ioBoostRequested ioBoostError'
            header.update(zip(keys.split(),struct.unpack_from('<11I',buf,shift+3964+208*32+8)))
        if version>=10:
            header['capacityBytes']=header.pop('capacity')
            header['startBytes']=header.pop('minimum')
        samples=[]
        events=[]
        for i in range(208 if version>=8 else 40):
            a,b,n,blocked,need,acquired,ready,release=struct.unpack_from('<8I',buf,shift+3964+32*i)
            if not a:continue
            if ready:events.append((ready,1,n))
            if release:events.append((release,-1,-n))
            stall=max(0,ready-need) if i>1 and need else 0
            samples.append(dict(index=i,beginUs=a,endUs=b,bytes=n,
                MBps=round(n/(b-a),3) if b>a else '',producerWaitUs=blocked,
                needUs=need,readyUs=ready,releasedUs=release,consumerWaitUs=max(0,acquired-need),
                underflowUs=stall,cause='next compressed frame unavailable' if stall else ''))
        if samples and version>=10:
            with path.with_suffix('.buffer.csv').open('w',newline='') as f:
                w=csv.writer(f)
                w.writerow(['timeUs','availableFrames','availableBytes'])
                slots=used=0
                for t,d,n in sorted(events):
                    slots+=d
                    used+=n
                    w.writerow([t,slots,used])
        if samples:
            with path.with_suffix('.io.csv').open('w',newline='') as f:
                out=csv.DictWriter(f,fieldnames=samples[0])
                out.writeheader()
                out.writerows(samples)
        first=header.get('firstUs',0)
        finish=header['waitDone']
        if first and finish>first:
            intervals=[r['interval'] for r in rows[2:] if r['interval']]
            if intervals:
                header.update(onTimePct=round(100*sum(x<=1e6/fps+8000 for x in intervals)/len(intervals),2),
                              relativePct=round(100*sum(x<=1.08e6/fps for x in intervals)/len(intervals),2),longestHoldUs=max(intervals),maxStallUs=max((x['underflowUs'] for x in samples),default=0))
            header.update(lastReadUs=max((x['endUs'] for x in samples),default=0),
                          playbackReadBytes=sum(x['bytes'] for x in samples if first<x['endUs']<=finish))
            header.update(underflows=sum(x['underflowUs']>0 for x in samples),
                stalledUs=sum(x['underflowUs'] for x in samples),
                workerWaitUs=sum(x['producerWaitUs'] for x in samples),
                consumerWaitUs=sum(x['consumerWaitUs'] for x in samples),
                pacingWaitUs=sum(r['waitDuration'] or 0 for r in rows),
                overlapUs=sum(max(0,min(finish,x['endUs'])-max(first,x['beginUs'])) for x in samples))
            header.update(playbackMBps=header['playbackReadBytes']/(finish-first),
                          beforeMBps=sum(x['bytes'] for x in samples if x['endUs']<=first)/(first-start))
            if version>=10:
                for r,s in zip(rows[1:],samples):
                    assert r['number']==s['index']
                    r['ioWaitUs']=s['underflowUs']
                    r['wakeDelayUs']=max(0,r['waitEnd']-max(r['due'],r['waitStart']))
                    r['workUs']=sum(r[k+'Duration'] for k in ('decode','crc','draw'))
                    r['delayUs']=max(0,r['interval']-1e6/fps) if r['number']>1 else 0
                late=[r for r in rows[2:] if r['delayUs']>80000/fps]
                header.update(lateWithIO=sum(bool(r['ioWaitUs']) for r in late),
                              lateWithoutIO=sum(not r['ioWaitUs'] for r in late))
                for key in ('ioWaitUs','wakeDelayUs','workUs','delayUs'):rows[0][key]=''
            if not mode:
                # The full buffer is resident. Count unread blocks after each decode.
                events=[(gate,count-1,initialBytes)]
                for r in rows[1:]:
                    events.append((r['decodeEnd'],-1,0))
            # Queue includes the compressed slot held by the decoder.
            for field,k in [('Frames',1),('Bytes',2)]:
                level=area=0
                t=first
                levels=[]
                for event in sorted(events):
                    at=min(event[0],finish)
                    if at>t:
                        levels.append(level)
                        area+=(at-t)*level
                        t=at
                    if at==finish:break
                    level+=event[k]
                levels.append(level)
                area+=(finish-t)*level
                if not mode and field=='Bytes':
                    header.update(minBytes='',maxBytes='',avgBytes='')
                    # Full-mode reads are chunks, so per-frame unread bytes are unknown.
                    continue
                header['min'+field]=min(levels)
                header['max'+field]=max(levels)
                header['avg'+field]=round(area/(finish-first),2)
    log=path.with_name('GDI-Launcher.log')
    if log.exists():
        text=log.read_text()
        match=re.search(r'(\d+) ms exit=(\d+)',text)
        if match and f"child_pid={header['pid']}" in text.split():
            header.update(launcherMs=int(match[1]),launcherExit=int(match[2]))
    if "launcherMs" in header:
        header["reserveMs"]=20000-header["launcherMs"]
        child=re.search(r'(\d+) ms child_pid=',text)
        waited=re.search(r'(\d+) ms wait=',text)
        if child and waited:header["waitReserveMs"]=20000-int(waited[1])+int(child[1])
    for suffix,data in [('events',[header]),('frames',rows)]:
        if data:
            with path.with_suffix('.'+suffix+'.csv').open('w',newline='') as f:
                out=csv.DictWriter(f,fieldnames=data[0]);out.writeheader();out.writerows(data)
    return header,rows
if __name__=='__main__':
    for file in sys.argv[1:] or ['GDI-Live.bin']:
        print(file,decode(file)[0])
