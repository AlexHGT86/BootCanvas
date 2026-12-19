"""Run interactively on Windows, without Python optimization."""
from pathlib import Path
import subprocess as sp
import tempfile
import sys
import shutil
import time
import ctypes
import os

if not __debug__:
    raise RuntimeError('Assertions required')
root = Path(__file__).resolve().parents[1]
out = root/'out'
sys.path[:0] = [str(root/x) for x in ('tools/diagnostics', 'examples')]
from Decode import decode
from Pulse import frames
sys.path.insert(0,str(root/'tools'))
from Optimize import inspect,profile

with tempfile.TemporaryDirectory(dir=out, prefix='test space ') as folder:
    d = Path(folder)
    launcher = d/'BootLauncher.exe'
    worker = d/'Frames.exe'
    data = d/'10.gt'
    shutil.copy(out/launcher.name, launcher)
    cmd = [launcher, '--run']

    def check(code):
        actual = sp.run(cmd, timeout=26).returncode
        assert actual == code, (actual, code)

    assert sp.run([launcher]).returncode == 2
    check(10)
    shutil.copy(out/worker.name, worker)
    check(13)
    data.write_bytes(b'broken')
    check(14)
    with (d/'pulse.bgr').open('wb') as stream:
        for frame in frames():
            stream.write(frame)
    sp.run([sys.executable, root/'tools/converter/Pack.py', stream.name,
            d/'packed.gt'], check=True)
    assert (d/'packed.gt').read_bytes() == (out/'10.gt').read_bytes()
    blob = bytearray((d/'packed.gt').read_bytes())
    data.write_bytes(blob)
    index,fps,sizes=inspect(data)
    side=d/'10.bcp'
    def make(index=index,start=sizes[0],cap=sum(sizes)):
        return profile(index,fps,start,cap,dict(diagnostic=True))
    check(20)  # missing
    for invalid in (make()[:-1],make()+b'x',make(start=sizes[0]+1),
                    make(cap=max(sizes)-1),make(start=sum(sizes)),make(index=bytes(1024))):
        side.write_bytes(invalid)
        check(20)
    badplan=bytearray(make())
    badplan[-1]^=1
    side.write_bytes(badplan)
    check(20)
    side.write_bytes(make())
    data.write_bytes(blob[:-1])
    check(14)
    data.write_bytes(blob + b'x')
    check(14)
    bad = blob.copy()
    bad[40:44] = b'\xff'*4
    data.write_bytes(bad)
    check(14)
    bad = blob.copy()
    bad[1024:1040] = bytes(16)
    data.write_bytes(bad)
    check(19)
    blob[48] ^= 1  # CRC of frame 1
    data.write_bytes(blob)
    check(20)  # mismatched frame table
    side.write_bytes(make(index=blob[:1024]))
    check(14)  # matching plan cannot bypass the raw frame CRC
    side.write_bytes(make())
    shutil.copy(out/'10.gt', data)
    check(0)
    header, rows = decode(d/'GDI-Live.bin')
    assert header['exitCode'] == 0 and len(rows) == 40
    assert all(r['completed'] for r in rows)
    assert header['loadedBytes'] == len(blob) and header['preloadUs'] > 0
    assert header['peakKiB'] and header['launcherExit'] == 0
    assert header['animationUs'] and header['fps'] and header['blackWaitUs']
    assert all(not r['ioStart'] and not r['bytes'] for r in rows)
    # Address only this test worker's popup, without injecting global input.
    user = ctypes.windll.user32
    user.FindWindowW.restype = ctypes.c_void_p
    with sp.Popen(cmd) as proc:
        for attempt in range(150):
            time.sleep(.01)
            window = ctypes.c_void_p(user.FindWindowW('BootCanvasPlayer', 'BootCanvas'))
            owner = ctypes.c_ulong()
            if window and user.GetWindowThreadProcessId(window, ctypes.byref(owner)):
                if f'child_pid={owner.value}' in (d/'GDI-Launcher.log').read_text().split():
                    assert user.PostMessageW(window, 0x100, 27, 0)
                    break
        assert proc.wait(timeout=25) == 5
    print('Playback and conversion OK', header['returned'], 'us', flush=True)
    shutil.copy(out/'Stall.exe', worker)
    start = time.monotonic()
    with sp.Popen(cmd) as proc:
        time.sleep(1)
        check(4)
        pid = int((d/'GDI-Launcher.log').read_text().split('child_pid=')[1].split()[0])
        kernel = ctypes.windll.kernel32
        handle = kernel.OpenProcess(0x100000, False, pid)
        assert handle
        try:
            assert kernel.WaitForSingleObject(handle, 0) == 258
            assert proc.wait(timeout=25) == 30
            assert 20 <= time.monotonic()-start < 26
            assert kernel.WaitForSingleObject(handle, 2000) == 0
        finally:
            kernel.CloseHandle(handle)
    print('Single instance and timeout OK')
