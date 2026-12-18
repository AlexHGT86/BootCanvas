from pathlib import Path
import struct,csv,sys,re,statistics,math
def decode(path):
    path=Path(path)
    buf=path.read_bytes()
    assert len(buf)==4096
    header=dict(zip('pid ready openStart openEnd headerStart headerEnd finalWait waitDone returned result destroyStart destroyEnd summary exiting exitCode overhead'.split(),struct.unpack_from('<16I',buf)))
    names='number due ioStart ioEnd bytes crcStart crcEnd waitStart waitEnd drawStart drawEnd actual cumulative completed decodeStart decodeEnd'.split()
    rows=[]
    for i in range(60):
        r=dict(zip(names,struct.unpack_from('<16I',buf,64+64*i)))
        if not any(r.values()):break
        assert r['number']==i
        for key in ('io','crc','wait','draw','decode'):
            a,b=r[key+'Start'],r[key+'End']
            r[key+'Duration']=b-a if a and b else ''
        r['late']=max(0,r['drawStart']-r['due']) if i and r['drawStart'] and r['due'] else ''
        r['nominal']=100000*i
        r['interval']=r['actual']-rows[-1]['actual'] if i and r['actual'] else ''
        rows.append(r)
    if not header['returned']:header['result']=''
    if not header['exiting']:header['exitCode']=''
    version,start,end,total,reads,peak=struct.unpack_from('<6I',buf,3904)
    if version in (5,6):
        header.update(loadedBytes=total,readCalls=reads,peakKiB=peak or '')
        if end>start:
            header.update(preloadUs=end-start,MBps=round(total/(end-start),3))
    if rows:
        header['blackUs']=rows[0]['actual']
    if len(rows)>1 and rows[1]['completed']:
        first=rows[1]['actual']
        header.update(firstUs=first,blackWaitUs=first-rows[0]['actual'])
        if len(rows)==40 and rows[-1]['completed'] and header['waitDone']>first:
            duration=header['waitDone']-first
            header.update(animationUs=duration,fps=round(39e6/duration,3))
            gaps=sorted(r['interval'] for r in rows[2:])
            header.update(meanUs=statistics.mean(gaps),minUs=gaps[0],maxUs=gaps[-1],
                          stdUs=statistics.pstdev(gaps),p95Us=gaps[math.ceil(.95*len(gaps))-1],
                          p99Us=gaps[-1],lateFrames=sum(r['late']>8000 for r in rows[1:]))
            if version==6:
                cpu=struct.unpack_from('<I',buf,3928)[0]
                header.update(cpuUs=cpu,cpuPercentOneCore=round(cpu*100/duration,3))
    log=path.with_name('GDI-Launcher.log')
    if log.exists():
        text=log.read_text()
        match=re.search(r'(\d+) ms exit=(\d+)',text)
        if match and f"child_pid={header['pid']}" in text.split():
            header.update(launcherMs=int(match[1]),launcherExit=int(match[2]))
    for suffix,data in [('events',[header]),('frames',rows)]:
        if data:
            with path.with_suffix('.'+suffix+'.csv').open('w',newline='') as f:
                out=csv.DictWriter(f,fieldnames=data[0]);out.writeheader();out.writerows(data)
    return header,rows
if __name__=='__main__':
    for file in sys.argv[1:] or ['GDI-Live.bin']:
        print(file,decode(file)[0])
