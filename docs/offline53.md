# Phase 5C.3 offline streaming

Local experiment only. Retain the 5C.2 branch for its environment-driven test programs. The current launcher still requests the 10 FPS GT04 layout with 39 data images and a leading black frame. Tests/Verify53.py and tests/check.py supersede the earlier trial harnesses on this branch.

## Preparing an animation

Use trusted media in a separate preview directory. Start with a new explicit full reference profile, preview the animation and decode the trace. Keep the original trace. Example from the repository root after building the sample as in README:

```powershell
python -B tools/Optimize.py out/10.gt out/plans - - out/GDI-Live.frames.csv
python -B tests/Verify53.py out/10.gt out/plans out/verify 0:ideal 0:15 1:15 2:15 0:20 0:40 0:10
```

The optional third and fourth optimizer arguments are a local root containing BootCanvas-5B-*/Login-* and BootCanvas-5C-*/Login-* archives, and a legacy raw-frame CSV. An explicit fifth argument overrides estimated CPU work with a matching measured frame CSV. Use a fresh output directory each time. Standard Python 3.13 only. A preview uses candidate0.bcp renamed to 10.bcp beside 10.gt. Keep these profiles, media and raw traces outside Git.

The optimizer enumerates all cumulative frame boundaries within 128, 256 and 512 MiB clipped to the payload, deduplicating identical budgets. It handles arbitrary frame durations from FPS, elapsed decode, CRC and draw, release after decode, partial capacity, rebasing and a final hold. For other rates the GT04 count, trace layout and launcher contract still need a separate revision. No higher-rate assets are produced.

frames.csv gives the cumulative demand schedule. delays.json contains deterministic service times for each simulated frame. matrix.csv gives every combination, best.csv one choice per scenario. The first three numbered binary profiles include the matching JSON predictions. Choose the fastest start meeting 90 percent within period plus 8 ms, a provisional 400 ms single-hold ceiling and a modeled total below 20 seconds across ideal, 40, 20 and 15 decimal MB/s. Break ties with total time and longest hold. The 400 ms ceiling is an experimental choice. Inspect the 10 MB/s stress case separately. Timings start at payload reading and end after the last hold. They exclude launcher, window setup and shutdown. Engine timings start at launcher entry. Sim.exe adds cancellable waits after actual reads. Timer overhead and cache effects remain. No simulation is compiled into Frames.exe.

Recorded 5C service times replay individual reads. The older 5B and 5A data provide only aggregate bandwidth here. The 5A mean is a historical input. The incomplete raw trace is scaled by bytes, extending its last observed rate. These approximations cannot reproduce actual login scheduling. The variable test cycles through 40/10/40 MB/s in 8 MB blocks. Each pause scenario stops for 650 ms at one of 25, 50 and 75 percent. Work uses per-frame medians of archived decode, CRC and rendering durations.

## Runtime contract

10.bcp stores eleven little-endian uint32 fields followed by UTF-8 metadata. The fields are magic BCP1, GT04 header CRC32, FPS, width, height, start bytes, capacity, explicit full flag, metadata length, metadata CRC32 and CRC32 of the preceding ten fields. The GT04 index covers offsets, compressed sizes and all raw-frame CRCs. The offline whole-file SHA-256 is available for audit. The worker avoids a second full read and verifies uncompressed data by CRC before drawing. This protects against accidental mismatches and corruption, without cryptographic authentication. Invalid profiles exit 20. The full flag is required for a payload-sized start.

An asynchronous reader writes directly into a byte ring. It may read part of a frame up to the exact capacity. Only complete frames are published. At a wrap the consumer joins only that frame in reusable scratch memory. A frame's bytes cannot be overwritten before decompression completes. The producer waits only for capacity or cancellation in the ordinary build. The startup event is published at the selected complete boundary. A missing frame leaves the last image on screen. Trace v10 records byte limits, each wait, completed reads and display intervals. Queue statistics count published frames, excluding partial reads.

## Local validation

A test setup initially attempted to inspect the six-byte invalid fixture before restoring the synthetic input. Corrected the ordering and reran checks including incompatible sidecars, corrupted frames, ESC, single instance and timeout. All passed. Two optimizer runs produced identical plans and matrices. A 5,454,968-byte diagnostic ring forced wraparound and completed all frames in 99 reads including the header. Each larger candidate budget reduced to 128,173,717 bytes.

| Service | Start bytes | First ms | Total ms | Waits | Longest ms | On time % |
|---|---:|---:|---:|---:|---:|---:|
| Ideal |63448831|69|3978|0|101|100|
| 40 |63448831|1657|5574|0|101|100|
| 20 |63448831|3235|7153|0|101|100|
| 15 |63448831|4298|8750|3|359|92.11|
| 10 |63448831|6419|13024|7|546|81.58|
| 15 |68770028|4645|8740|2|282|97.37|
| 15 |74104093|5002|8937|0|101|100|
| 10 |90366971|9098|13012|1|102|100|

On the third 5C trace a 14-frame gate started at 6308 ms, the primary gate at 7252 ms and explicit full at 7833 ms. The earlier gate remains attractive on recovering traces but misses the 15 MB/s steady-state goal. No sign-in trial was performed.

## Approved early-start preset

Use the animation-independent settings in production53.toml. The local binary includes the input digest and schedule predictions and stays outside source control.

```powershell
python -B tools/Bind53.py out/10.gt docs/production53.toml out/plans/candidate0.json out/10.bcp
```

Generate plans on the same input first. The preset must land on a complete frame boundary. It prioritizes observed sign-ins over synthetic steady bandwidth. Login53.py takes the source directory, a BootCanvas-5C3-* archive below the historical archive root, an existing output root and a legacy raw CSV. Run once after each sign-in before another launch. Each verified login creates a fresh simulation matrix, leaving previous data and the installed profile untouched. Archive the manual baseline with Capture53.py Manual separately.
