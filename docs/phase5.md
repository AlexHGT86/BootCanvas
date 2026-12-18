# Phase 5 A — full preload experiment

Baseline [private alpha](https://github.com/AlexHGT86/BootCanvas/commit/7bbb784110f82589bd62fdf56d17edeb4d162856), tag v0.1.0-alpha. This branch is experimental. Only compressed GT04, 39 native 2560×1440 data frames plus black, 10 fps, is accepted. Legacy and scaled inputs remain available on main.

After black, reserve and commit the file size (1024 to 1024 + 39 × 2 × 11059200 bytes). Read and validate the 1024-byte header, then fill the same allocation sequentially in at most 4 MiB requests. Verify offsets, bounds, exact sizes and packed flags. Close the file before decoding. Windows can still page memory. Escape is dispatched between requests and at frame waits, so a blocking call can delay it. Launcher supervision still covers preload and playback together.

The trace adds six DWORDs at byte 3904 (version 5, preload start/end in us, bytes, reads, peak working set in KiB sampled at playback return). Decode.py joins the matching launcher log for total and exit. Black and first presentation use worker-relative draw completion. Black wait includes preload and the first decode. Animation runs from first data presentation through final hold. FPS = 39 divided by that duration in seconds. Exclude row 1 from steady intervals. GDI completion is a software proxy. Missing end events after timeout do not imply zero cost.

## Reproduction

Build the tag in a separate checkout and copy its two executables to out/alpha in this checkout. Build this branch with -Tests, generate the sample and run tests/check.py per README. Run python -B tests/compare.py PATH_TO_EXTERNAL_GT04 with a temporary directory outside Git. The local input copy warms the cache. Six foreground runs in alpha/A/A/alpha/alpha/A order, no cache flush or sign-in. All 40/40, exit 0. Output columns follow table order. Each cell is an independent median of three runs.

|Metric|Alpha|A|
|---|---:|---:|
|Black ms|8.029|7.702|
|First data ms|117.502|111.616|
|Black wait ms|109.397|103.914|
|Animation ms|4115.671|4142.112|
|Effective fps|9.476|9.415|
|Launcher ms|4276|4301|
|Observed peak working set MiB (25 ms polling)|39.355|154.777|
|Max steady interval ms|113.243|116.247|
|Mean steady interval ms|105.659|106.359|
|Total decode ms|584.486|581.883|
|Frame read ms|23.028|0|
|Preload ms|—|34.124|
|Effective cached MB/s|—|3756.146|
|Read calls (alpha payload only, A including header)|39|32|
|Preloaded bytes|0|128174741|

A launcher totals were 4290, 4309 and 4301 ms versus 4276, 4297 and 4256 ms. No demonstrated warm speedup. Current pacing adds draw time and scheduling delay to the 100 ms hold. No frames skipped. The throughput includes allocation and validation and does not measure storage bandwidth.

Regression suite passed including truncated and trailing data, invalid block size, corrupt compressed payload, CRC failure, missing files, targeted Escape message, duplicate launcher and forced job termination at 20 seconds. Physical keyboard focus, out-of-memory injection and sign-in remain untested.

Next, with approval, run one real sign-in with only the worker changed and a verified rollback copy. Preserve the trace before another launch. Compare black wait, read time, intervals and timeout margin. Consider B if black wait or memory dominates. Consider C only if sustained decode or read stalls warrant overlap. Neither is implemented.
