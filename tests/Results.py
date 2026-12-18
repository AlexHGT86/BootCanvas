from pathlib import Path
import sys,csv
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools/diagnostics'))
from Decode import decode
root=Path(sys.argv[1])
data=[]
for path in sorted(root.glob('*/GDI-Live.bin')):
    h,r=decode(path)
    assert h['launcherExit']==h['exitCode']==0 and len(r)==40 and all(x['completed'] for x in r)
    h.update(run=path.parent.name,frames=len(r),steadyLate=sum(x['late']>8000 for x in r[2:]),
             decodeUs=sum(x['decodeDuration'] for x in r[1:]),drawUs=sum(x['drawDuration'] for x in r[1:]))
    data.append(h)
    print(h['run'],*(round(h[x]/1000) for x in ['firstUs','animationUs','maxUs','stalledUs','overlapUs','peakKiB']),
          h['underflows'],h['initialFrames'],h['steadyLate'])
with (root/'results.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=data[0])
    w.writeheader()
    w.writerows(data)
