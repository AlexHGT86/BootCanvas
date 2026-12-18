# Measurements

Phase 4 median.csv and experiment notes summarize three manual runs per variant on a fully signed-in system with uncontrolled caches. Decimal MB and milliseconds.

|1440p variant|MB|Read|Decode|CRC|GDI|Playback|Launcher total|
|---|---:|---:|---:|---:|---:|---:|---:|
|Raw|431.31|84.04|0|31.09|142.98|4218|4291|
|XPRESS-Huffman|128.17|20.03|577.64|28.46|139.01|4246|4322|

Preparation overlaps the planned hold time. Do not add these costs to the nominal four seconds.

## Actual sign-in

The earlier raw trace completed through frame 35. Across 36 reads, positioning and reading took 18.036 s versus 28.7 ms CRC and 130.7 ms GDI. This was the largest measured interval and may include thread descheduling. Physical storage latency was not isolated.

The operator reported two successful compressed restarts with 40/40 frames and exit 0 each. The retained latest launcher log shows 13.270 s total, worker black at 1.124 s and playback end at 11.461 s relative to worker entry, 39 data frames plus black, zero skipped and 29 late by over 8 ms. No separate first-run duration was verified. Manual timing does not predict sign-in performance.
