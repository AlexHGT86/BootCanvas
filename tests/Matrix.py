"""Run a foreground matrix using a same-volume test input and no media copies."""
from pathlib import Path
import tempfile, os, sys, shutil, subprocess, struct

root=Path(__file__).resolve().parents[1]
out=root/'out'
results=out/sys.argv[2]
results.mkdir()
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    os.link(Path(sys.argv[1]).resolve(),d/'10.gt')
    shutil.copyfile(out/'BootLauncher.exe',d/'BootLauncher.exe')
    shutil.copyfile(out/'Sim.exe',d/'Frames.exe')
    for profile in map(int,sys.argv[3:]):
        variants=[(2,4,32),(0,4,32)]
        if not os.getenv('PAIRED'):
            variants.extend([(1,4,16),(1,10,16),(1,20,24),(1,30,32)])
        elif profile%2:
            variants.reverse()
        for mode,minimum,cap in variants:
            label=f'{profile}-{mode}-{minimum}'
            dest=results/label
            dest.mkdir()
            env=dict(os.environ,BC_SIM=str(profile),BC_MODE=str(mode),
                     BC_MIN=str(minimum),BC_CAP=str(cap))
            rc=subprocess.run([d/'BootLauncher.exe','--run'],env=env,timeout=26).returncode
            for name in ['GDI-Live.bin','GDI-Frames.log','GDI-Launcher.log']:
                shutil.copyfile(d/name,dest/name)
            buf=(dest/'GDI-Live.bin').read_bytes()
            print(label,rc,len(buf),struct.unpack_from('<8I',buf,3932),flush=True)
            if rc or len(buf)!=12288:
                raise RuntimeError(label)
