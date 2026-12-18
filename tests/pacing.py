"""Run five paired foreground comparisons on one same-volume input."""
from pathlib import Path
import ctypes as c
import csv, os, shutil, statistics, subprocess, sys, tempfile, time

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools/diagnostics'))
from Decode import decode
out = root/'out'
k = c.windll.kernel32
k.OpenProcess.restype = c.c_void_p


def cpu(handle):
    times = [c.c_ulonglong() for _ in range(4)]
    if not k.GetProcessTimes(handle, *(c.byref(x) for x in times)):
        raise c.WinError()
    return (times[2].value + times[3].value)/10


def run(d, variant):
    shutil.copyfile(out/('Phase5A.exe' if variant=='A' else 'Frames.exe'), d/'Frames.exe')
    log = d/'GDI-Frames.log'
    log.unlink(missing_ok=True)
    with subprocess.Popen([d/'BootLauncher.exe', '--run']) as proc:
        while proc.poll() is None:
            text = log.read_text() if log.exists() else ''
            if 'first_data_frame=1' in text:
                break
            time.sleep(.002)
        else:
            raise RuntimeError(proc.returncode)
        pid = int(text.split('pid=')[1].split()[0])
        handle = c.c_void_p(k.OpenProcess(0x1000, False, pid))
        try:
            start = cpu(handle)
            result = proc.wait(timeout=23)
            used = cpu(handle)-start
        finally:
            k.CloseHandle(handle)
    h, rows = decode(d/'GDI-Live.bin')
    assert result == h['launcherExit'] == 0 and len(rows)==40
    assert all(r['completed'] and not r['ioStart'] for r in rows)
    late = int(log.read_text().split('late_over_8ms=')[1].split()[0])
    data = {x:h[x] for x in ('meanUs','minUs','maxUs','stdUs','p95Us','p99Us',
                             'animationUs','fps','launcherMs','preloadUs','peakKiB')}
    data.update(late=late, cpuPct=round(100*used/h['animationUs'],3))
    return data


with tempfile.TemporaryDirectory() as folder:
    d = Path(folder)
    if d.is_relative_to(root):
        raise ValueError('External temporary directory required')
    os.link(Path(sys.argv[1]).resolve(), d/'10.gt')
    shutil.copyfile(out/'BootLauncher.exe',d/'BootLauncher.exe')
    results = []
    for variant in 'ABBAABBAAB':
        data = run(d,variant)
        results.append(dict(version=variant,**data))
        print(variant, round(data['meanUs']),round(data['stdUs']),data['late'],flush=True)
    with (out/'pacing.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=results[0])
        writer.writeheader()
        writer.writerows(results)
    for variant in 'AB':
        print(variant,{x:round(statistics.median(r[x] for r in results
                       if r['version']==variant),3) for x in data})
