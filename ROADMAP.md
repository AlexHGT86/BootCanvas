# Required development sequence

## Phase 5B — Validate 10 fps pacing
Validate the tested worker at three real Windows sign-ins. Keep the launcher and integration fixed. Compare startup, preload, decode, rendering and pacing with 5A using matching definitions. Report missing baseline fields and differences in conditions.

## Phase 5C — Startup and preloading at 10 fps
Use full RAM preload as the reference. Evaluate staged and asynchronous loading, dynamic startup buffers, ring buffers and other technically justified approaches. Select the architecture using reproducible measurements. Keep 10 fps fixed.

## Phase 5D — Highest reliable frame rate
Start at 60 fps with the selected architecture. Step down as necessary through candidates such as 45, 30, 25, 20 and 15 fps. Decide from real sign-in trials, startup latency, pacing and stability. Preserve native 2560 × 1440, lossless quality and every frame.

## Phase 5E — Release preparation
Complete stability testing, documentation and release preparation before subsequent integration work.

## Phase 6 — Windows integration
Compare sign-in mechanisms including Task Scheduler and Group Policy. Investigate earlier full-screen black and avoiding desktop flashes.

## Later
Simplify conversion, installation and removal. Explore configurable resolution and frame rate, graphical settings and broader Windows compatibility testing.
