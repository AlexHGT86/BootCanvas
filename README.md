# BootCanvas

**Native Windows sign-in animation engine · C++17 · Windows 11 x64 · Alpha**

BootCanvas turns prepared video frames into a full-screen animation during interactive Windows sign-in. Instead of launching a general-purpose media player, it uses a small native launcher and a dedicated playback engine with a custom binary container, lossless frame compression, asynchronous streaming and precise frame scheduling.

The project started as a personal desktop customization experiment. Its next goal is to make custom sign-in animations accessible to other users through a documented workflow and, eventually, **BootCanvas Studio**, a graphical authoring application.

> [!WARNING]
> BootCanvas runs in the interactive user session, not during BIOS, UEFI, Windows bootloader or secure desktop startup. Explorer starts independently. A seamless transition, an early black screen and smooth playback are not guaranteed on every system. Preview before configuring any sign-in trigger. Never disable security features or change authentication to make an animation work.

## Alpha Testers Wanted

BootCanvas is looking for technically experienced Windows users interested in testing an experimental native sign-in animation engine.

The goal is to evaluate playback performance, startup behavior and stability across different hardware configurations. Experience with PowerShell, Git and basic Windows troubleshooting is recommended.

Successful and failed tests are equally valuable. Please report hardware specifications, Windows version, animation settings, measured FPS, loading times, buffer underflows and subjective playback behavior through GitHub Issues. Remove personal paths, usernames, credentials and other private information from diagnostics before sharing.

Start with a manual preview. Automatic sign-in playback is optional and requires a working recovery option. BootCanvas is MIT-licensed and intended to remain free to use.

## Current status

Phase 5D.1 playback development is complete. The current main branch contains the validated streaming engine; the existing v0.1.0-alpha tag remains a historical release. The project is still an alpha, not a general-purpose installer or a production-ready public release.

- Native C++ launcher and GDI frame player; no external media player required at playback.
- GT04 legacy and GT05 variable-length binary animation containers.
- Independent XPRESS-Huffman compressed frames using the Windows Compression API, with CRC32 integrity checks.
- Sequential producer/consumer streaming, configurable byte-based preloading and a bounded compressed-data ring buffer.
- High-resolution timing, ordered playback without intentional frame skipping, cancellation and an independent 20-second launcher timeout.
- Offline profile generation, simulated I/O tests and detailed binary runtime diagnostics.

### Current limits

| Parameter | Current implementation |
| --- | --- |
| Platform | Windows 11 x64; broader compatibility unverified |
| Stored resolution | 2560 × 1440, top-down BGR24 |
| GT05 frame rate | Integer 1–30 FPS; 30 FPS validated on the development PC |
| GT05 frame count | 2–120 stored frames, plus an implicit black frame |
| GT04 legacy | 39 stored frames at 10 FPS |
| Typical animation | 120 frames at 30 FPS, approximately 4 seconds |
| Compressed ring budget | Up to 512 MiB, capped by payload size |
| Start threshold | Complete-frame boundary, no greater than the ring budget or payload |
| Playback deadline | 20 seconds including startup and loading |
| Output | Silent full-screen playback on the primary display |

The ring budget is not a limit on total process memory. Lower frame rates or longer sequences must still fit the timeout. The current format has no audio, inter-frame video codec, arbitrary resolution support or hardware video decoder.

### Development benchmark

Three reported real sign-in trials with a 30 FPS, 1440p sequence and the final approximately 200 MiB preload / 384 MiB ring-budget configuration:

| Metric | Trial 1 | Trial 2 | Trial 3 |
| --- | ---: | ---: | ---: |
| FPS | 30.002 | 29.997 | 29.995 |
| On-time intervals (reported) | 100% | 97.48% | 95.80% |
| Longest frame interval | 34.59 ms | 39.12 ms | 40.00 ms |
| Buffer underflows | 0 | 0 | 0 |
| Skipped frames | 0 | 0 | 0 |
| Total runtime | 8.492 s | 7.874 s | 7.907 s |

All 360 stored frames completed. These are development-machine results, not minimum hardware requirements or guarantees. GDI completion timestamps are not direct measurements of monitor scanout. The test configuration had Windows Search indexing disabled; disabling it is not a requirement or recommendation for other users.

## Build and preview

Requirements: PowerShell, the complete Zig 0.15.2 x64 distribution and 64-bit Python 3.13 (standard library only). Put zig.exe and python.exe on PATH or specify their locations. The build uses Zig's Clang, MinGW headers, dlltool and LLD. Windows supplies the runtime DLLs; no separate Windows SDK is required.

From the repository root, using a clean output folder:

```powershell
./scripts/build/Build.ps1 -Tests
python -B examples/Pulse.py out/10.gt
python -B tools/Optimize.py --reference out/10.gt out/10.bcp
Start-Process ./out/BootLauncher.exe -ArgumentList --run -Wait -PassThru
python -B tools/diagnostics/Decode.py out/GDI-Live.bin
```

The sample is an original expanding and contracting rectangle. The reference profile loads the entire compressed payload before playback and is intended for a local preview, not an optimized sign-in configuration. It rejects payloads above 512 MiB. The current player requires a matching profile file; a missing or invalid profile is rejected.

For a portable compiler use `-Zig 'D:/tools/zig/zig.exe'`. Close other BootCanvas instances before previewing. Press Escape in the focused playback window to cancel. Some development tests deliberately exercise full-screen playback and the timeout; run them only in a controlled environment.

## Create your own animation

Use trusted media you have permission to use. FFmpeg is an optional conversion-time dependency, not a playback dependency. The following example prepares four seconds at 30 FPS from an input with at least four seconds of video:

```powershell
ffmpeg -i input.mp4 -vf "fps=30,scale=2560:1440" -frames:v 120 -pix_fmt bgr24 -f rawvideo custom.bgr
python -B tools/converter/Pack.py custom.bgr custom.gt 30 120
python -B tools/Optimize.py --reference custom.gt custom.bcp
```

This example stretches other aspect ratios; crop or letterbox deliberately if needed. The raw intermediate is approximately 1.33 GB. The converter requires exactly the requested number of complete frames and refuses existing output files. Compression is lossless relative to the prepared BGR24 frames, not necessarily the original source video.

In a separate preview folder, place BootLauncher.exe, Frames.exe and the matching custom.gt/custom.bcp pair renamed to 10.gt and 10.bcp. Run the launcher with --run. Keep a known-good copy and never mix profiles with different animation files. If the full reference exceeds the budget, the current workflow requires a separately generated streaming profile; a general-purpose automatic wizard is planned, not implemented.

The offline optimizer in tools/Optimize.py uses matching measured decode/CRC/draw data and simulated I/O scenarios to produce candidate profiles. It is currently a development tool rather than a universal hardware calibration utility. A successful desktop preview does not establish sign-in performance.

## Deployment and recovery

The existing portable install/restore scripts are legacy tools that copy three runtime files and verify SHA-256 manifests. They do **not** yet include the required 10.bcp profile. Do not treat them as a complete deployment solution for the current engine.

For manual preview, keep all four runtime files together in a private, writable folder. Preserve a verified backup before replacing anything. No automatic sign-in registration is included in the current package. The historical integration uses Task Scheduler at interactive logon; safe setup, removal and rollback for other users are planned.

If experimenting with a manual sign-in trigger, understand how to disable that trigger before enabling it. Stop playback before removing files, remove only your own BootCanvas trigger and folder, and preserve your original media and settings. Do not alter the Windows shell, bootloader, secure desktop, authentication or security services.

## Planned: BootCanvas Studio

A separate graphical application is planned to let users select a video or image sequence, choose resolution and FPS presets, trim or retime the animation, create a binary package, benchmark hardware, preview playback and explicitly approve optional sign-in installation.

Proposed presets include Lightweight, Balanced, Smooth and Custom. Additional resolutions, longer animations, automatic profile selection, installation and recovery are future work. The native playback engine will remain independent of the GUI.

See [ROADMAP.md](ROADMAP.md) for milestones and release criteria.

## Documentation and contributions

- [Architecture](docs/architecture.md), [animation format](docs/animation-format.md), [benchmarks](docs/benchmarks.md) and [development history](docs/development-history.md) contain historical design information; some sections predate GT05 and streaming profiles.
- [Contributing](CONTRIBUTING.md) and [security](SECURITY.md) describe project rules.
- Keep personal media, paths, logs and credentials out of version control.

## Disclaimer

BootCanvas is experimental software provided "as is", without warranty of any kind.

Use this software at your own risk. Sign-in animations may behave differently depending on hardware, system configuration and Windows updates.

Always maintain a working recovery option and test animations before enabling automatic playback.

To the extent permitted by applicable law, the author and contributors disclaim liability for damages, data loss or system disruptions resulting from the use of this software.

See the MIT License for the applicable license terms.

## AI-Assisted Development

BootCanvas is a human-directed, AI-assisted software project.

AI tools, including ChatGPT and OpenAI Codex, have been used extensively for architecture planning, implementation, debugging, performance optimization, testing and documentation.

Project requirements, design decisions, acceptance criteria and real-world validation are directed by the maintainer.

AI assistance does not guarantee correctness, security or reliability. Contributions, independent reviews and constructive feedback are welcome.

Licensed under the [MIT License](LICENSE).
