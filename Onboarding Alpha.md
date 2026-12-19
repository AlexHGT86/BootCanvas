\# BootCanvas – Alpha Onboarding



Welcome to the BootCanvas working alpha.



BootCanvas is an experimental native Windows sign-in animation engine. This alpha is intended for technically experienced users who are comfortable with PowerShell, Git and basic Windows troubleshooting.



The primary goal is to evaluate playback performance, startup behavior and stability across different hardware configurations.



\## 1. Build prerequisites



\- Windows 11 x64

\- Git

\- Zig 0.15.2

\- Python 3.11.9 or 3.13

\- PowerShell



Download Zig from https://ziglang.org/download/ and extract the archive to a directory of your choice.



You can either add Zig to your PATH or specify the executable location explicitly.



No administrator privileges are required for building BootCanvas or running a manual preview.



\## 2. Clone the repository



```powershell

git clone https://github.com/AlexHGT86/BootCanvas.git

cd BootCanvas

```



\## 3. Build BootCanvas



Adjust the following example path to match your local Zig installation:



```powershell

$zig = "C:\\Tools\\zig\\zig.exe"



powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\\scripts\\build\\Build.ps1" -Zig $zig -Tests

```



If Zig is already available through your PATH:



```powershell

powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\\scripts\\build\\Build.ps1" -Tests

```



The execution policy override applies only to the launched PowerShell process. It does not permanently change Windows security settings. Administrative Group Policy restrictions may still apply.



The build script checks compiler availability, reports the detected version and displays build progress.



Other Zig versions may work but have not been validated.



A successful build creates:



| File | Purpose |

|---|---|

| BootLauncher.exe | Launcher and process supervision |

| Frames.exe | Native animation playback engine |

| Sim.exe | Simulation test utility |

| Stall.exe | Stall test utility |



All build artifacts are stored in the `out` directory.



The `-Tests` option compiles the test utilities but does not execute them.



\## 4. Generate the example animation



BootCanvas includes a neutral procedural animation for initial testing.



```powershell

python -B examples/Pulse.py out/10.gt

python -B tools/Optimize.py --reference out/10.gt out/10.bcp

```



These commands generate the animation and its corresponding buffer profile.



No external video files or additional Python packages are required for this example.



\## 5. Run a manual preview



Save any active work before starting the fullscreen preview.



```powershell

Start-Process .\\out\\BootLauncher.exe -ArgumentList --run -Wait -PassThru

```



The animation should play in fullscreen and terminate automatically.



Press Escape to interrupt playback while the player has focus.



This preview does not install BootCanvas or configure automatic Windows sign-in playback.



\## 6. Read playback diagnostics



```powershell

python -B tools/diagnostics/Decode.py out/GDI-Live.bin

```



Relevant diagnostic values include:



\- `targetFPS`: configured playback frame rate

\- `fps`: measured playback frame rate

\- `onTimePct`: frame timing punctuality

\- `underflows`: buffer underflow count

\- `lateFrames`: delayed frames

\- `preloadUs`: initial preload duration in microseconds

\- `peakKiB`: reported peak player memory usage

\- `launcherMs`: total launcher runtime in milliseconds

\- `exitCode`: player exit code

\- `launcherExit`: launcher exit code



The included example is intentionally lightweight. Successful example playback does not guarantee equivalent performance with complex animations or during Windows sign-in.



\## 7. Current alpha limitations



\- Windows 11 x64 is the primary target platform.

\- Playback resolution is currently fixed at 2560 × 1440.

\- Integer frame rates from 1 to 30 FPS are supported.

\- Animation packages support up to 120 stored frames.

\- Playback is silent and targets the primary display.

\- Custom animations require conversion into the BootCanvas animation format.

\- Hardware compatibility is still being evaluated.

\- Automatic sign-in integration and installation tooling are not yet ready for general use.



Start with manual previews. Do not configure automatic sign-in playback without understanding the recovery procedure.



See the README and project documentation for additional technical details and known limitations.



\## 8. Report your results



Successful and unsuccessful tests are equally valuable.



When opening a GitHub Issue, please include:



\- CPU, GPU and RAM

\- Storage type

\- Windows version and build

\- Zig and Python versions

\- BootCanvas commit SHA

\- Animation resolution, frame rate and package size

\- Relevant playback diagnostics

\- Subjective playback behavior

\- Whether the test was a manual preview or a sign-in test



To identify your tested revision:



```powershell

git rev-parse HEAD

```



Remove personal usernames, local file paths, credentials and other private information before publishing diagnostics.



Do not upload private animations or complete system traces containing personal information.



\## 9. License and safety



BootCanvas is MIT-licensed and provided as experimental software without warranty.



Use it at your own risk. Review the source code, understand the current limitations and maintain a working recovery option before experimenting with automatic sign-in integration.



Thank you for helping test BootCanvas.

