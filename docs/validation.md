# Alpha packaging checks

Windows 11 x64, Zig 0.15.2 and Python 3.13.13. No production writes or sign-in changes.

|Change|Check|
|---|---|
|Relative includes, configurable Zig path and isolated out directory|Clean rebuild under a path containing spaces produced identical SHA-256 values for both executables.|
|Neutral mutex and window names|40 completed rows, exit 0 and duplicate launcher exit 4. Names are independent of historical installations. Never run both together.|
|Replace private GT03 and wallpaper inputs with 39 BGR frames|CLI output matched the generated pulse byte for byte. Player decoded all frames and checked CRC.|
|Relocate decoder|4096-byte trace parsed into two CSV files with 40 completed frames.|
|Replace machine-bound deployment and recovery with portable copies|Install dry run, copy and fresh restore succeeded. Modified backup rejected.|

Invalid arguments, absent worker, missing animation, short header and changed CRC returned 2, 10, 13, 14 and 14. The stall fixture produced launcher exit 30. The original process-existence assertion failed because opening a PID does not establish liveness. The corrected test captured a running process handle and verified it signaled after timeout. Sample worker returned at 4.418 s in the repeat run.

Escape handling was reviewed in source only. No real sign-in, physical display capture, legacy format regression or other machine was tested. The sample and test binaries are generated locally. No bundled third-party implementation or media was identified. Confirm ownership and fill in LICENSE before distribution.
