"""Copy one completed Phase 5C.3 trace to a fresh archive before decoding."""
from datetime import datetime
import json,re,struct,sys,shutil
from pathlib import Path
if __package__:
    from .Decode import decode
else:
    from Decode import decode

def capture(src,root,kind):
    if kind not in ('Manual','Login','Trial'):
        raise ValueError(kind)
    def stamp(path):
        return datetime.fromisoformat(path.read_text().split()[0])
    start=stamp(src/'GDI-Launcher.log')
    suffix=start.strftime('%Y%m%d-%H%M%S-%f')
    if any(root.glob('*-'+suffix)):
        raise FileExistsError('Duplicate run '+suffix)
    dest=root/(kind+'-'+suffix)
    dest.mkdir(parents=True)
    print(dest)
    for name in ('GDI-Launcher.log','GDI-Frames.log','GDI-Live.bin'):
        shutil.copyfile(src/name,dest/name)
        if (src/name).read_bytes()!=(dest/name).read_bytes():
            raise ValueError('Trace changed during capture')
    path=dest/'GDI-Live.bin'
    modern=path.stat().st_size==16384
    if struct.unpack_from('<I',path.read_bytes(),8256 if modern else 3904)[0]!=(11 if modern else 10):
        raise ValueError('Unsupported trace')
    h,rows=decode(path)
    worker=dest/'GDI-Frames.log'
    offset=round((stamp(worker)-start).total_seconds()*1000)
    h['workerDelayMs']=offset
    for key in ('black','first','decision','gate','lastRead'):
        if h.get(key+'Us'):
            h['launcher'+key[0].upper()+key[1:]+'Ms']=offset+h[key+'Us']/1000
    skip=re.search(r'skipped=(\d+)',worker.read_text())
    h.update(frames=sum(bool(r['completed']) for r in rows),skipped=int(skip[1]) if skip else None,
             steadyLate=sum((r['late'] or 0)>8000 for r in rows[2:]))
    for key in ('decode','draw','crc'):
        h[key+'TotalUs']=sum(r[key+'Duration'] or 0 for r in rows[1:])
    if modern:
        h['frames']-=1  # exclude the initial blackout
    (dest/'summary.json').write_text(json.dumps(h,indent=2))
    print(h)
    if (h.get('launcherExit')!=0 or h['exitCode']!=0 or h['frames']!=(h['expectedRows']-1 if modern else 40) or h['skipped']!=0
        or 'pid='+str(h['pid']) not in worker.read_text().split()
        or not h.get('waitReserveMs') or h['fallback'] or h['profile']
        or h['mode']!=4 or h['startBytes']!=h['initialBytes']
        or h['loadedBytes']!=(src/'10.gt').stat().st_size):
        raise ValueError('Inspect archived run before proceeding')
    preset=struct.unpack_from('<11I',(src/'10.bcp').read_bytes())
    with (src/'10.gt').open('rb') as f:
        magic,fps,count,slots=struct.unpack('<4I',f.read(16))
    index=4096 if magic==0x35305447 else 1024
    if (fps,count)!=(h['targetFPS'],h['expectedRows']) or slots!=count-1:raise ValueError('Timeline mismatch')
    if (preset[5]!=h['startBytes'] or preset[7] or
        min(preset[6],h['loadedBytes']-index)!=h['capacityBytes']):
        raise ValueError('Unexpected configuration')
    import csv
    with (dest/'GDI-Live.io.csv').open() as f:
        io=list(csv.DictReader(f))
    if (len(io)!=slots or sum(int(x['bytes']) for x in io)+index!=h['loadedBytes']
        or any(int(x['endUs'])<int(x['beginUs']) for x in io)):
        raise ValueError('Incomplete I/O trace')
    (dest/'verified').touch()
    print('OK - archived login runs',len(list(root.glob('Login-*/verified'))),'/ 3')

if __name__=='__main__':
    capture(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
