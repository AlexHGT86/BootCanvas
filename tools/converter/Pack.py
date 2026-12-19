"""Pack top-down BGR24 frames into the Phase 4 production profile."""
import ctypes as c
from pathlib import Path
import struct
import sys
import zlib

N = 2560*1440*3


def pack(frames, output, fps=10, slots=39):
    if not 1<=fps<=30 or not 2<=slots<=120:raise ValueError("invalid timeline")
    legacy=(fps,slots)==(10,39)
    cab = c.WinDLL('cabinet', use_last_error=True)
    handle = c.c_void_p()
    if not cab.CreateCompressor(4, None, c.byref(handle)):
        raise c.WinError(c.get_last_error())
    try:
        buf = c.create_string_buffer(2*N)
        head = bytearray(1024 if legacy else 4096)
        struct.pack_into('<4I', head, 0, 0x34305447 if legacy else 0x35305447, fps, slots+1, slots)
        with output.open('xb') as out:
            out.write(head)
            count = 0
            for count, data in enumerate(frames, 1):
                if count > slots or len(data) != N:
                    raise ValueError('Expected full BGR24 frames')
                n = c.c_size_t()
                if not cab.Compress(handle, data, N, buf, len(buf), c.byref(n)):
                    raise c.WinError(c.get_last_error())
                struct.pack_into('<5I', head, 16+20*count, out.tell(),
                                 n.value, N, zlib.crc32(data), 1)
                out.write(buf[:n.value])
            if count != slots:
                raise ValueError('Incomplete input')
            out.seek(0)
            out.write(head)
    finally:
        cab.CloseCompressor(handle)


if __name__ == '__main__':
    source, target = map(Path, sys.argv[1:3])
    fps,slots=map(int,sys.argv[3:]) if len(sys.argv)>3 else (10,39)
    if source.stat().st_size != slots*N:
        raise ValueError('Wrong input length')
    with source.open('rb') as stream:
        pack(iter(lambda: stream.read(N), b''), target, fps, slots)
