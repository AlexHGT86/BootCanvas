# GT04 production profile

All integers are unsigned little-endian 32-bit. Bytes 0–15 contain ASCII GT04, fps 10, count 40 and 39 stored blocks. A zero-filled 1024-byte header reserves entry 0 for synthetic black. At 16 + 20 × i for i = 1…39 store absolute payload offset, encoded length, raw length, CRC32 of raw bytes (zlib convention) and packed flag 1. Payloads start at 1024, contiguous through EOF.

Each independent Windows Compression API XPRESS-Huffman block (algorithm 4) expands to 11,059,200 top-down BGR bytes, 7680 bytes per row. Encoded length must be positive and at most twice this raw size. The reader also accepts uniform flag 0 for raw blocks, 1920×1080 intermediate frames and legacy GT03 raw files. The last image must be 2560×1440. Pack.py emits only the compressed 1440p profile.

## Phase 5D.1 development

GT05 retains the GT04 little-endian fields and 20-byte block entries. Its index
is 4096 bytes including zero padding. Entry zero denotes the independent
startup blackout. Count includes that entry. Slots equals count minus one
and specifies 2 to 120 actual images at 1 to 30 integer FPS. The BCP1 profile
binds the CRC32 of the entire index. The legacy 10.gt and 10.bcp names are
deployment slots. The rate comes from the validated index and matching profile.
GT04 remains the 1024-byte 10 FPS reference with 39 images plus blackout.

Pack.py input.bgr output.gt 30 120 consumes exactly 120 BGR24 frames.
ReplayRate.py takes a test directory with 10.gt and full*/GDI-Live.bin,
a verified reference directory and a fresh results directory. Each 250 ms
window starts relative to the first payload read. Completed bytes count
whole compressed images at completion. The model distributes bytes over
the observed read interval and uses a separate tail assumption after EOF.
The request sensitivity adds 500 microseconds per simulated request.
The selection screen uses at least 90 percent within +8 percent and
a maximum interval of 100 ms. Extra waits exist only in the model.

Trace v11 uses 128 rows and stores fps, count and index length at byte 15024.
The buffer timeline counts ready frames through decoder release. Partial
reads are excluded. Late intervals with a coincident consumer wait can also
include processing delays. GDI completion does not measure panel visibility.
