# BootCanvas roadmap

The goal is to evolve the validated native playback engine into a safe, approachable tool for creating custom Windows sign-in animations. This roadmap describes intentions, not release dates or promises of compatibility.

## Completed: phases 1–5D.1 — Playback foundation

- [x] Native launcher, supervised player, cancellation and timeout.
- [x] Full-screen GDI output and ordered frame playback.
- [x] GT04/GT05 binary containers, XPRESS-Huffman compression and CRC32 validation.
- [x] RAM preloading, high-resolution scheduling and asynchronous compressed-data ring buffering.
- [x] Offline profile generation, simulated I/O and runtime diagnostics.
- [x] Real sign-in validation at 1440p / 30 FPS on the development PC.
- [x] Final preload/ring-budget tuning for the personal installation.

Keep this engine as the known-good baseline. Do not change working playback behavior without regression tests.

## Phase 6 — General-purpose engine and tooling

- [ ] Synchronize format, architecture, benchmark and deployment documentation with the current source.
- [ ] Provide a reproducible clean-checkout workflow with matching animation/profile generation.
- [ ] Update portable installation, manifests and restore tools to include the profile.
- [ ] Design versioned format support for configurable dimensions and longer timelines; preserve legacy compatibility.
- [ ] Evaluate 720p, 1080p, 1440p and 2160p presets, with 4K experimental until measured.
- [ ] Validate FPS presets of 10, 15, 20, 25 and 30; retain explicit limits and reject unsupported combinations.
- [ ] Define safe frame-count, duration, memory and file-size limits; check arithmetic and malformed input.
- [ ] Unify conversion and profile generation into a documented CLI with clear errors and safe output handling.
- [ ] Benchmark decoding, rendering and streaming separately; offer conservative profile recommendations based on matching data.

Higher limits must be justified by measurements, not simply increased. Keep the independent timeout and cancellation safeguards; reject configurations that cannot fit the supported playback window.

## Phase 7 — BootCanvas Studio

A separate authoring and configuration application. The GUI must not be required at sign-in. Python with PySide6 is a candidate, not a committed dependency.

- [ ] Select video files or image sequences; validate source and conversion dependencies.
- [ ] Choose supported resolution, FPS, aspect-ratio handling, trim range and playback speed.
- [ ] Create Boot Sequence: convert source frames, pack the container and generate a matching profile.
- [ ] Offer Lightweight, Balanced, Smooth and Custom presets with estimated storage and RAM costs.
- [ ] Benchmark and preview using the actual native engine; report timing, underflows and memory.
- [ ] Optionally export the final frame as a wallpaper, without silently changing desktop settings.
- [ ] Provide progress, cancellation, useful error messages and a safe output directory.
- [ ] Keep source media unchanged; handle temporary files and failed conversions safely.

## Phase 8 — Safe Windows integration and compatibility

- [ ] Evaluate supported interactive sign-in triggers without replacing the shell or modifying boot/security components.
- [ ] Require a successful preview, clear risk disclosure and explicit user approval before enabling sign-in playback.
- [ ] Show the exact changes to be made; use least privilege and avoid authentication or credential changes.
- [ ] Implement transactional installation, verified backup, rollback and complete removal of BootCanvas-owned settings.
- [ ] Preserve independent cancellation and timeout behavior; provide recovery instructions that work without Studio.
- [ ] Test clean installations, upgrades, interrupted operations, invalid profiles and recovery.
- [ ] Test different CPUs, GPUs, RAM sizes, storage types, Windows 11 versions and monitor configurations.
- [ ] Compare desktop benchmarks with real sign-in trials; report limitations and failures.
- [ ] Keep Windows services and security settings unchanged by default; do not require disabling indexing or antivirus.

No automatic reboot. No promise of appearing before Explorer or of a visible black transition. The application must remain optional and recoverable.

## Phase 9 — Public release preparation

- [ ] Review license obligations for optional conversion and GUI dependencies.
- [ ] Audit parsers, installer permissions, failure paths and diagnostic privacy.
- [ ] Provide reproducible builds, versioned packages, checksums and a neutral sample animation.
- [ ] Publish a quick-start guide, supported hardware/configuration matrix, troubleshooting and recovery guide.
- [ ] Document known limitations and distinguish stable from experimental features.
- [ ] Prepare release notes and a feedback process.
- [ ] Obtain explicit maintainer approval before publishing artifacts or changing repository visibility.

## Release gates

A candidate must pass format and playback regression tests, preserve safety controls, demonstrate complete playback without intentional frame skips, and report real sign-in performance separately from simulation. Installation and removal must be tested with recovery available. Unsupported configurations must fail safely.

The project remains alpha until these gates are met. BootCanvas is a user-session animation tool, not a replacement for Windows boot or authentication components.
