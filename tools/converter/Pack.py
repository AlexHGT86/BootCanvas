"""Pack 39 top-down BGR24 frames into the Phase 4 production profile."""
import ctypes as c
from pathlib import Path
import struct
import sys
import zlib

N = 2560*1440*3


def pack(frames, output):
    cab = c.WinDLL('cabinet', use_last_error=True)
    handle = c.c_void_p()
    if not cab.CreateCompressor(4, None, c.byref(handle)):
        raise c.WinError(c.get_last_error())
    try:
        buf = c.create_string_buffer(2*N)
        head = bytearray(1024)
        struct.pack_into('<4I', head, 0, 0x34305447, 10, 40, 39)
        with output.open('xb') as out:
            out.write(head)
            count = 0
            for count, data in enumerate(frames, 1):
                if count > 39 or len(data) != N:
                    raise ValueError('Expected 39 full BGR24 frames')
                n = c.c_size_t()
                if not cab.Compress(handle, data, N, buf, len(buf), c.byref(n)):
                    raise c.WinError(c.get_last_error())
                struct.pack_into('<5I', head, 16+20*count, out.tell(),
                                 n.value, N, zlib.crc32(data), 1)
                out.write(buf[:n.value])
            if count != 39:
                raise ValueError('Incomplete input')
            out.seek(0)
            out.write(head)
    finally:
        cab.CloseCompressor(handle)


if __name__ == '__main__':
    source, target = map(Path, sys.argv[1:])
    if source.stat().st_size != 39*N:
        raise ValueError('Expected exactly 431308800 bytes')
    with source.open('rb') as stream:
        pack(iter(lambda: stream.read(N), b''), target)
