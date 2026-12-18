# Phase 5C — compressed frame ring

Baseline dfefd8a is the Phase 5B reference. All tests are foreground runs with a warm local file. No sign-in timing can be inferred from them.

## Configuration

Build with scripts/build/Build.ps1 -Tests. Production Frames.exe fixes dynamic mode 2, capacity 32 and minimum 4. Only Sim.exe accepts the variables below. Set these values only in the child process environment for experiments.

|Variable|Values|
|---|---|
|BC_MODE|0 full, 1 fixed threshold control, 2 dynamic|
|BC_CAP|1–39 compressed slots, default 32|
|BC_MIN|1–capacity complete frames, default 4|

The fixed controls use 4, 10, 20 and 30 of 39 payload frames (approximate frame percentages, not byte percentages). The first four payloads total only 537,453 bytes on the test input. The first 30 total 79,498,233 of 128,173,717 payload bytes.

The launcher, job timeout, CRC, decode, top-down BGR, draw and QPC scheduling remain unchanged. After the header check one producer owns the file cursor. It reads directly into a slot sized for the largest compressed block that will reuse it. A per-index event publishes readiness. A second event permits reuse only after decompression. The UI waits on readiness, worker termination and messages. Shutdown signals cancellation, interrupts synchronous I/O if necessary and joins the worker. The existing job timeout bounds a stuck process. On an empty queue playback waits for the required frame. Existing 5B pacing rebases after a late draw.

Dynamic startup requires the minimum count and 4 decimal MB of observations. Use the slower of total prefix throughput and the slowest completed window of at least 4 MB. For each future frame, estimate service time for its cumulative missing bytes, add 20% and 750 ms, and require it to fit before the scheduled draw. At capacity, if still unsafe, keep the prefix and switch to full storage before the first wrap. This can exceed the requested ring capacity, up to 39 frames. There is no second file read. This fallback uses frame reads rather than the reference's chunk reads. It cannot guarantee delivery during a future unobserved stall.

## Reproduction

Use an external, trusted GT04 file on the same volume as the temporary directory. The harness creates a temporary hard link. No input is committed. Choose a new output directory name each time.

```powershell
python -B tests/Matrix.py D:/test/10.gt trial 0 3 2 4 5 1
python -B tests/Results.py out/trial
python -B tests/Interrupt.py D:/test/10.gt
```

Set PAIRED=1 in the test process environment to run only full and dynamic variants. Add profile 6 for the later pause. Run tests/check.py with the synthetic example with production defaults for corruption, cancellation, single instance and timeout regression checks.

Only the test binary Sim.exe includes simulated waits. BC_SIM defaults to 0. Profiles 1–3 approximate 10, 32 and 40 decimal MB/s. Profile 4 cycles 40/10/40 in 8 MB ranges. Profiles 5 and 6 interrupt 40 MB/s for 650 ms at 64 or 96 MB. Profile 7 blocks the producer to test cancellation and timeout. The wait covers the residual target time after each actual read. Timer granularity and contention reduce observed rates. Simulated I/O duration includes this wait.

Trace version 8 uses 12 KiB. Decode.py produces events, frames and I/O CSVs. The I/O index identifies a frame in ring mode and a chunk in reference mode. Underflows count requests after frame one where publication followed demand, including waits masked by the remaining frame budget. The trigger is an unavailable compressed frame. The trace cannot identify a physical cause. Queue levels include the decoding slot and are time weighted from first completed draw through final hold. Full mode has no slot releases, so unread bytes are unspecified. Overlap is read/service time intersecting that interval. First-image timing starts at worker entry. CPU covers playback in units of one logical core. GDI completion is the presentation proxy.

## Exploratory results

The first heuristic extrapolated the slowest single read and fell back in every throttled scenario. The final estimator uses windows and a larger capacity. Fixed controls below are from the exploratory build. All completed without skipping. Each cell reports underflow count.

|Profile|4|10|20|30|
|---|---:|---:|---:|---:|
|Unthrottled|0|0|0|0|
|10|24|23|15|3|
|32|7|6|0|0|
|40|0|0|0|0|
|Variable|18|17|9|0|
|Pause at 64 MB|9|7|0|0|

At 10 MB/s the four-frame control waited about 11 s for missing blocks, extending the animation to 13.14 s. The worst single interval across these controls reached 560 ms. A fast first frame alone is insufficient.

## Final paired session

One pair per profile, alternating order by profile parity. All 14 runs completed 40/40 with exit 0. No post-start underflows or steady draw starts more than 8 ms late. Milliseconds from worker entry to first completed data draw.

|Profile|Full|Dynamic|Frames at gate|
|---|---:|---:|---:|
|Unlimited|117|117|11|
|10 MB/s|13109|13127|39 (fallback)|
|32 MB/s|4242|2552|29|
|40 MB/s|3484|2118|29|
|Variable|6490|6530|39 (fallback)|
|Pause at 64 MB|4097|1633|26|
|Pause at 96 MB|4082|2117|29|

The earlier tuned run at 64 MB fell back before playback. The threshold is sensitive to observed service times. These short trials do not guarantee safe playback on future sign-ins. The controlled production trial uses mode 2, capacity 32 and minimum 4. Trace v8 appends the forecast cost and decision time after the sample array. A fallback records the rejected forecast at capacity. Playback bytes count whole reads completed between first draw and final hold. Reserve is 20 seconds minus launcher elapsed time, a conservative proxy. A 32-slot queue saves little peak memory for this input. The benefit is overlap. A 30-second test-only stall returned 5 on targeted Escape and 30 on timeout. The ordinary executable ignored the simulation profile.
