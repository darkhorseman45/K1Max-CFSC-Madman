# Memory fix and native cutter sequence
[Wiki Home](Home.md)

## Memory fix
The 2023 S11 test printer had approximately 193 MiB usable RAM, no swap and repeated Linux OOM kills of Klipper. The kernel's temporary fragmentation boost raised the low-memory watermarks. The successfully tested adjustment sets `vm.watermark_boost_factor=0` and rewrites the existing, unchanged `vm.min_free_kbytes` to reset the active boost. It does not lower the native reserve. This disables fragmentation-driven boosting, may affect large contiguous allocations on other kernels, and does not create more physical RAM.

For existing permanent-root installations, while idle, transfer this release into /usr/data and run:
```sh
cd /usr/data/Alliance-K1Max-CFSC-Release-RC5
sh install.sh memory-install
sh install.sh memory-status
```
No reboot is required to apply it. A backup of patch.sh is retained. After reboot, check:
```sh
cat /proc/sys/vm/watermark_boost_factor
cat /proc/sys/vm/min_free_kbytes
```
Expected first value: 0. The second remains the native base (1765 KiB on the author's machine). To remove the legacy hook, run `sh install.sh memory-restore` and reboot while idle. Fresh RC5 applies the same command from its startup scripts in both modes. For a legacy passive launcher, run `sh runtime/memory-tune.sh apply` at startup after SSH connection.

## Cutter
Native hardware control remains in charge: feed with cutter RIGHT verified once, native cut, native rewind, native second cutter cycle, native next feed. Double cut reuses the built-in second-cut path and is restricted to reviewed native function bytecode. No additional latch or retry mechanism. Existing RC4 installs should follow the migration steps in the quick start; do not reinstall prior cutter guards. The stock stage-7 driver is preserved on fresh install; the default runtime override is 4 mm only when native stage 7 requests it. If a calibrated slot has its own feed value that profile takes precedence. See [validation](../VALIDATION.md).
