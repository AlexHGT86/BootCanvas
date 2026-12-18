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
    blob[48] ^= 1  # CRC of frame 1
    data.write_bytes(blob)
    check(14)
    shutil.copy(out/'10.gt', data)
    check(0)
    header, rows = decode(d/'GDI-Live.bin')
    assert header['exitCode'] == 0 and len(rows) == 40
    assert all(r['completed'] for r in rows)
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
