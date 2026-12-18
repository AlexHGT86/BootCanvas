# Runtime and diagnostics

BootLauncher accepts exactly --run. It resolves Frames.exe beside itself, sets the working directory there and passes #10. Separate session-local mutexes reject duplicate launchers and workers. A private kill-on-close Job Object receives the child atomically at creation. The launcher waits independently for 20 seconds after process startup and closes the job on completion or timeout. This limit excludes launcher initialization. The worker checks job membership, which does not authenticate its parent.

The primary-screen topmost popup paints black before opening 10.gt. Two buffers alternate between display and input. Each read, optional Cabinet decompression and CRC check precedes the remaining wait. StretchDIBits and GdiFlush submit the frame. The next deadline follows actual completion by 100 ms. Blocking I/O can delay Escape and window messages. A different display geometry may stretch the image.

Common exits include 0 success, 2 arguments, 4 duplicate, 5 cancellation, 10 missing player, 13 open failure, 14 format/read/CRC failure, 18 decoder initialization, 19 decode failure and 30 launcher timeout.

GDI-Launcher.log and GDI-Frames.log use relative milliseconds. GDI-Live.bin maps 4096 bytes with a 64-byte event header and up to 60 rows of 16 little-endian DWORDs each. Phase 4 Decode.py emits events and frames CSV beside the input. Timing fields use microseconds, zero indicates an unreached boundary. A terminated process may leave incomplete rows. Save traces before another launch overwrites them. Do not mix Phase 3 traces with this decoder.
