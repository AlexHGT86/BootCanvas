# GT04 production profile

All integers are unsigned little-endian 32-bit. Bytes 0–15 contain ASCII GT04, fps 10, count 40 and 39 stored blocks. A zero-filled 1024-byte header reserves entry 0 for synthetic black. At 16 + 20 × i for i = 1…39 store absolute payload offset, encoded length, raw length, CRC32 of raw bytes (zlib convention) and packed flag 1. Payloads start at 1024, contiguous through EOF.

Each independent Windows Compression API XPRESS-Huffman block (algorithm 4) expands to 11,059,200 top-down BGR bytes, 7680 bytes per row. Encoded length must be positive and at most twice this raw size. The reader also accepts uniform flag 0 for raw blocks, 1920×1080 intermediate frames and legacy GT03 raw files. The last image must be 2560×1440. Pack.py emits only the compressed 1440p profile.
