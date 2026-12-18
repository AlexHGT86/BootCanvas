# Phase 5B — frame pacing

Build ac3dbad separately and retain its worker as out/Phase5A.exe. Build this checkout with -Tests. Run python -B tests/pacing.py PATH_TO_GT04 on Windows with a same-volume external temporary directory and a trusted input. The test uses a temporary hard link, never writes the input, and reports out/pacing.csv. Do not run older compare.py for this comparison.

QPC microseconds schedule draw starts every 100 ms from the first data draw. Decode, CRC and rendering consume this budget. A high-resolution waitable timer wakes the message loop, with ordinary timed message waits as fallback. Draw starts over 8 ms late reset the schedule. Draws taking over 8 ms restart the interval at completion. This conservative policy can lengthen playback under load. The final image holds for 100 ms. Trace version 6 adds worker CPU microseconds at byte 3928, sampled from first data draw completion through final hold using GetProcessTimes.

Five foreground runs each, ABBAABBAAB, fully logged in. All ten completed 40 frames including black, exit 0. Per-run medians below use 38 consecutive data-frame intervals from GDI completion timestamps, not physical scanout. Population SD and nearest-rank percentiles. With 38 samples P99 equals the maximum. Late counts use the worker log (>8 ms past scheduled draw start, including first data frame). The decoder also provides microsecond-based late counts, which can differ from A's integer-ms log.

|Metric|5A|5B|
|---|---:|---:|
|Mean interval ms|111.619|99.990|
|Min / max ms|103.758 / 119.995|98.640 / 101.414|
|SD ms|4.778|0.575|
|P95 / P99 ms|119.407 / 119.995|101.166 / 101.414|
|Late frames per run|16|0|
|Animation ms (39 data frames including last hold)|4348.858|3899.980|
|FPS|8.968|10.000|
|Launcher ms|4514|4058|
|Preload ms|32.464|31.818|
|Peak worker KiB|158488|158480|
|CPU % of one logical core|21.477|20.836|

Both CPU estimates sample worker kernel + user time externally from detection of the first frame log to process exit, divided by animation time. Poll delay, accounting granularity and teardown introduce uncertainty. No clear CPU advantage. No 5B sign-in data. Operator-reported 5A sign-in averages were 10074 ms launcher, 2767 ms preload, 4332 ms animation, 9.002 fps. Keep these separate from foreground measurements.
