"""Interleave alpha and A on a temporary local copy outside the checkout."""
import ctypes as c
from pathlib import Path
import tempfile, shutil, sys, subprocess, time, statistics

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools/diagnostics'))
from Decode import decode
kernel = c.windll.kernel32
kernel.OpenProcess.restype = c.c_void_p
results = {'alpha': [], 'A': []}
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    if d.is_relative_to(root):
        raise ValueError('Choose an external temp directory')
    shutil.copyfile(sys.argv[1], d/'10.gt')
    for name in ['alpha','A','A','alpha','alpha','A']:
        src = root/'out'
        if name == 'alpha':
            src /= name
        for exe in ['BootLauncher.exe','Frames.exe']:
            shutil.copy(src/exe, d/exe)
        log = d/'GDI-Launcher.log'
        log.unlink(missing_ok=True)
        peak = 0
        with subprocess.Popen([d/'BootLauncher.exe','--run']) as proc:
            handle = None
            try:
                while proc.poll() is None:
                    if not handle and log.exists() and 'child_pid=' in log.read_text():
                        pid = int(log.read_text().split('child_pid=')[1].split()[0])
                        handle = c.c_void_p(kernel.OpenProcess(0x410,False,pid))
                    if handle:
                        counters = (c.c_size_t*9)()
                        if kernel.K32GetProcessMemoryInfo(handle,c.byref(counters),72):
                            peak = max(peak,counters[1])
                    time.sleep(.025)
            finally:
                if handle:
                    kernel.CloseHandle(handle)
            assert proc.returncode == 0
        h,r = decode(d/'GDI-Live.bin')
        assert len(r)==40 and all(x['completed'] for x in r) and h['launcherExit']==0
        intervals = [x['interval']/1000 for x in r[2:]]
        row = [h[k]/1000 for k in ('blackUs','firstUs','blackWaitUs','animationUs')]
        row += [h['fps'],h['launcherMs'],peak/1048576,max(intervals),statistics.mean(intervals),
                sum(x['decodeDuration'] or 0 for x in r)/1000,
                sum(x['ioDuration'] or 0 for x in r)/1000,h.get('preloadUs',0)/1000,
                h.get('MBps',0),h.get('readCalls',39),h.get('loadedBytes',0)]
        results[name].append(row)
        print(name, row, flush=True)
for name,rows in results.items():
    print(name,'median', [round(statistics.median(col),3) for col in zip(*rows)])
