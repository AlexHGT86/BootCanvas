"""Run selected offline plans against real decoding, rendering and launcher."""
import datetime,json,os,shutil,struct,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'tools'),str(root/'tools/diagnostics')]
from Optimize import inspect,profile
from Decode import decode
out=root/'out'
source=Path(sys.argv[1]).resolve()
plan=Path(sys.argv[2])
dest=Path(sys.argv[3])
dest.mkdir()
delays=json.loads((plan/'delays.json').read_text())
header,fps,sizes=inspect(source)
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    os.link(source,d/f'{fps}.gt')
    shutil.copyfile(out/'BootLauncher.exe',d/'BootLauncher.exe')
    for test in sys.argv[4:]:
        variant,name=test.split(':')
        target=dest/(variant+'-'+name)
        target.mkdir()
        if variant.isdigit():
            binary=(plan/('candidate'+variant+'.bcp')).read_bytes()
        else:
            full=variant=='full'
            n=len(sizes) if full else int(variant[1:])
            cap=max(sizes) if variant.startswith('w') else sum(sizes)
            binary=profile(header,fps,sum(sizes[:n]),cap,dict(diagnostic=True),full)
        (d/f'{fps}.bcp').write_bytes(binary)
        (d/'delay.bin').write_bytes(struct.pack(f'<{len(sizes)}I',*delays[name]))
        shutil.copyfile(out/('Frames.exe' if name=='ideal' else 'Sim.exe'),d/'Frames.exe')
        rc=subprocess.run([d/'BootLauncher.exe','--run'],timeout=26).returncode
        for f in ('GDI-Launcher.log','GDI-Frames.log','GDI-Live.bin',f'{fps}.bcp'):
            shutil.copyfile(d/f,target/f)
        h,r=decode(target/'GDI-Live.bin')
        def time(file):return datetime.datetime.fromisoformat((target/file).read_text().split()[0])
        offset=time('GDI-Frames.log')-time('GDI-Launcher.log')
        h['launcherFirstMs']=round(offset.total_seconds()*1000+h.get('firstUs',0)/1000,3)
        (target/'summary.json').write_text(json.dumps(h,indent=2))
        print(test,rc,*(h.get(k) for k in 'initialFrames launcherFirstMs launcherMs underflows stalledUs longestHoldUs onTimePct fps waitReserveMs'.split()),flush=True)
        assert rc==h['exitCode']==0 and len(r)==len(sizes)+1 and all(x['completed'] for x in r)
        assert h['initialBytes']==h['startBytes'] and h['maxBytes']<=h['capacityBytes']
        assert h['loadedBytes']==source.stat().st_size and not h['fallback']
        assert h['profile']==(0 if name=='ideal' else 8)
        assert 'skipped=0' in (target/'GDI-Frames.log').read_text()
