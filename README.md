# BootCanvas

> Local [Phase 5C.3 offline planning](docs/offline53.md). Earlier [Phase 5C](docs/ring.md) and [Phase 5B](docs/pacing.md) are references. Only compressed native 1440p GT04 is accepted. See [measurements and limitations](docs/phase5.md).

**v0.1.0-alpha · Windows 11 x64 · C++17**

BootCanvas plays a custom full-screen animation during interactive Windows sign-in. It grew out of experiments with slow video-player startup and visible desktop transitions. A small launcher supervises a native GDI player that draws black first and then displays every frame in order.

This is a user-session application. It cannot animate BIOS, UEFI, the bootloader or the secure desktop. It leaves Windows system files, bootloader and shell intact. Explorer starts independently. Smooth playback and appearance before the desktop are **not guaranteed**.

## Build and preview

Use PowerShell from the repository root, the complete Zig 0.15.2 x64 distribution and 64-bit Python 3.13 (standard library only). Put zig.exe and python.exe on the command search path or specify their locations directly. The build uses Zig's Clang, MinGW headers, dlltool and LLD. Windows provides GDI, Cabinet and the other runtime DLLs. No external player or Windows SDK is required.

```powershell
./scripts/build/Build.ps1 -Tests
python -B examples/Pulse.py out/10.gt
python -B tools/Optimize.py --reference out/10.gt out/10.bcp
Start-Process ./out/BootLauncher.exe -ArgumentList --run -Wait -PassThru
python -B tools/diagnostics/Decode.py out/GDI-Live.bin
python -B tests/check.py
```

For a portable compiler pass `-Zig 'D:/tools/zig/zig.exe'` to Build.ps1. Run Pulse once per clean output folder. It generates an original expanding and contracting rectangle. The tests expect this sample, use about 450 MB of temporary storage, show full-screen windows and deliberately wait for a 20-second timeout. Close other BootCanvas instances first. Press Escape in the focused window to cancel playback. This will interrupt a successful playback test.

## Use your own artwork

Export 39 consecutive 2560×1440 images as a single headerless, top-down BGR24 stream. Frame zero is automatically black. Choose the final frame to match your desired desktop transition. With an existing FFmpeg installation and at least 3.9 seconds of input, for example:

```powershell
ffmpeg -i input.mp4 -vf "fps=10,scale=2560:1440" -frames:v 39 -pix_fmt bgr24 -f rawvideo out/custom.bgr
python tools/converter/Pack.py out/custom.bgr out/custom.gt
```

Scaling stretches other aspect ratios. Keep the sample separately and place the selected file beside the two executables as `10.gt` with its corresponding `10.bcp`. The converter refuses existing outputs. Discard partial files after errors. Use only trusted media you have rights to distribute.

## Historical portable deployment and recovery

The following alpha scripts omit the required 10.bcp sidecar. Do not deploy this experimental branch with these scripts.

Build and preview first. Use a private, writable folder. Keep a known-good portable copy with its manifest before changing assets. Both scripts accept -WhatIf and require a new destination.

```powershell
./scripts/install/Install.ps1 -Destination ./out/portable
./scripts/restore/Restore.ps1 -Backup ./out/portable -Destination ./out/recovered
```

Install copies the three runtime files and records SHA-256 hashes. Restore verifies a trusted copy and reconstructs it in another folder. After a failed copy, inspect the partial folder and retry in a fresh one. Test the recovered launcher with --run before switching folders. To uninstall, stop playback and remove only your portable copy after saving custom media. Neither script registers a sign-in trigger or manages an existing installation. The historical trigger ran BootLauncher.exe with --run at interactive logon. Automatic integration is outside this package.

Read [architecture](docs/architecture.md), [format](docs/animation-format.md), [measurements](docs/benchmarks.md), [history](docs/development-history.md) and [security](SECURITY.md). [MIT License](LICENSE).
