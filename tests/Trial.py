"""Foreground tests with one temporary hard link. No system settings."""
import csv,datetime,json,os,shutil,struct,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools/diagnostics'))
from Decode import decode
out=root/'out'
runs=out/sys.argv[3]
runs.mkdir()
traces=sorted(Path(sys.argv[2]).glob('Login-*/GDI-Live.io.csv'))
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    os.link(Path(sys.argv[1]).resolve(),d/'10.gt')
    shutil.copyfile(out/'BootLauncher.exe',d/'BootLauncher.exe')
    for scenario in sys.argv[4:]:
        num=int(scenario)
        if num:
            with traces[num-1].open() as f:
                rows=list(csv.DictReader(f))
            assert len(rows)==39
            (d/'delay.bin').write_bytes(struct.pack('<39I',*(int(x['endUs'])-int(x['beginUs']) for x in rows)))
        variants=['2040','3040','2140','3140','3240','3041','10120','10160','10200']
        if num and num!=3:variants=['3040','10160','10200']
        if not num:variants+=['native']
        if os.getenv('BC_TRIAL_VARIANTS'):
            variants=os.environ['BC_TRIAL_VARIANTS'].split(',')
        for variant in variants:
            native=variant=='native'
            assert not (native and num)
            m,p,n,w=(1,0,14,0) if native else map(int,(variant[0],variant[1],variant[2:-1],variant[-1]))
            dest=runs/(scenario+'-'+variant)
            dest.mkdir()
            shutil.copyfile(out/('Frames.exe' if native else 'Sim.exe'),d/'Frames.exe')
            env={k:v for k,v in os.environ.items() if not k.startswith('BC_')}
            env.update(BC_MODE=str(m),BC_MIN=str(n),BC_PRIORITY=str(p),BC_WORKER=str(w),
                       BC_SIM='8' if num else '0',BC_IOBOOST='1')
            rc=subprocess.run([d/'BootLauncher.exe','--run'],env=env,timeout=27).returncode
            for name in ('GDI-Launcher.log','GDI-Frames.log','GDI-Live.bin'):
                shutil.copyfile(d/name,dest/name)
            h,r=decode(dest/'GDI-Live.bin')
            def stamp(name):
                return datetime.datetime.fromisoformat((dest/name).read_text().split()[0])
            offset=stamp('GDI-Frames.log')-stamp('GDI-Launcher.log')
            h['launcherFirstMs']=round(offset.total_seconds()*1000+h['firstUs']/1000,3)
            (dest/'summary.json').write_text(json.dumps(h,indent=2))
            print(dest.name,*(h[k] for k in 'actualClass workerActual initialFrames launcherFirstMs onTimePct longestHoldUs underflows stalledUs fps launcherMs'.split()),flush=True)
            assert rc==h['exitCode']==0 and len(r)==40 and all(x['completed'] for x in r)
            assert h['mode']==m and h['requestedClass']==[32,32768,128][p] and h['workerRequest']==w
            assert h['actualClass']==h['requestedClass'] or h['classError']
            assert h['workerActual']==w or h['workerError']
            assert native or h['ioBoostError']==50
            if m==1:assert h['initialFrames']==n and not h['fallback']
