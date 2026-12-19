"""Exercise late interruption, cancellation and launcher timeout on the actual worker."""
from pathlib import Path
import tempfile, os, sys, shutil, subprocess, time, ctypes as c

root=Path(__file__).resolve().parents[1]
out=root/'out'
sys.path.insert(0,str(root/'tools/diagnostics'))
from Decode import decode
user=c.windll.user32
user.FindWindowW.restype=c.c_void_p
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    os.link(Path(sys.argv[1]).resolve(),d/'10.gt')
    shutil.copyfile(out/'BootLauncher.exe',d/'BootLauncher.exe')
    for exe,profile,expected in [('Frames.exe',7,0),('Sim.exe',6,0),('Sim.exe',7,5),('Sim.exe',7,30)]:
        shutil.copyfile(out/exe,d/'Frames.exe')
        env=dict(os.environ,BC_SIM=str(profile),BC_MODE='2',BC_MIN='4',BC_CAP='32')
        with subprocess.Popen([d/'BootLauncher.exe','--run'],env=env) as proc:
            if expected==5:
                time.sleep(1)
                w=c.c_void_p(user.FindWindowW('BootCanvasPlayer','BootCanvas'))
                pid=c.c_ulong()
                assert w and user.GetWindowThreadProcessId(w,c.byref(pid))
                assert f'child_pid={pid.value}' in (d/'GDI-Launcher.log').read_text().split()
                assert user.PostMessageW(w,0x100,27,0)
            rc=proc.wait(timeout=25)
            print(exe,profile,rc,flush=True)
            assert rc==expected
        if not rc:
            h,r=decode(d/'GDI-Live.bin')
            assert len(r)==40 and all(x['completed'] for x in r)
            assert h['profile']==(0 if exe=='Frames.exe' else 6)
            print({k:h[k] for k in ('firstUs','animationUs','fps','underflows','stalledUs','maxUs','initialFrames','fallback')},flush=True)
