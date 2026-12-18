"""Copy one completed Phase 5C.2 trace to a fresh archive before decoding."""
from datetime import datetime
import json,re,struct,sys,shutil
from pathlib import Path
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
    if struct.unpack_from('<I',path.read_bytes(),3904)[0]!=9:
        raise ValueError('Expected v9')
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
    (dest/'summary.json').write_text(json.dumps(h,indent=2))
    print(h)
    if (h.get('launcherExit')!=0 or h['exitCode']!=0 or h['frames']!=40 or h['skipped']!=0
        or 'pid='+str(h['pid']) not in worker.read_text().split()
        or h['requestedClass']!=h['actualClass'] or h['workerRequest']!=h['workerActual']
        or h['workerError'] or h['classError'] or not h.get('waitReserveMs')):
        raise ValueError('Inspect archived run before proceeding')
    if kind!='Trial' and (h['mode'],h['minimum'],h['initialFrames'],h['capacity'],h['profile'],
                          h['actualClass'],h['workerActual'],h['fallback'])!=(1,14,14,32,0,32,0,0):
        raise ValueError('Unexpected configuration')
    print('Archived login runs',len(list(root.glob('Login-*/summary.json'))),'/ 3')

if __name__=='__main__':
    capture(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
