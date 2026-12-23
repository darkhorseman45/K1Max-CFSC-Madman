# RC5 validation — December 21, 2026

## Owner field verification
- Printer: **Creality K1 Max S11, 2023 model**, CFS-C, DXC extruder. The owner confirms both passive and permanent root startup methods worked.
- The owner reported all print tests completed without Klipper errors after setting `vm.watermark_boost_factor=0` and rewriting the unchanged `min_free_kbytes` base. Camera capture was off. The kernel had killed Klipper during earlier memory-pressure events.
- A cutter issue remained the exception; native double-cut was requested to clear the path following rewind. Previous latch-based V1–V6 guards were removed and are not required. The RC5 stage-7 override is 4 mm, not 6 mm; only the existing precautionary seventh stage uses the default override. One cutter RIGHT readback is performed before native feeding.
- U17 UI, Fluidd header link, camera demand start/stop, calibration, load/unload, saved offset, Tip Lab and other existing features were reported in use. Configurations remain printer-specific.
- Automatic power-loss recovery V2 is included for reviewed native hashes. The owner previously observed incorrect Z after native recovery. V2 was installed, but successful recovery following a real outage is not individually established by the latest print report. Normal completed prints are not a power-loss test.

## Scope and limitations
This is a public release candidate based on the owner's working installation. It is not a universal firmware and it has not been independently fresh-installed on multiple printers. The new combined installer and permanent memory hook receive local/offline verification, not an additional hardware test. Do not assume any model label or firmware version alone establishes compatibility. Cutter fit, retraction, profiles and Z remain specific to each machine.

See [disclaimer](DISCLAIMER.md), [test results](TEST-RESULTS.txt) and component test logs. Historic RC4 documents and cutter experiments are not current installation recommendations.

## RC5.1 owner field verification — December 22, 2026
- Initially the native purge park was X0 Y50 and the carriage reached the extreme left near the frame during startup; the owner observed bent/curled filament. His saved purge profile starts X15 Y5.
- Owner manually changed START_PRINT to G1 X15 Y5 Z30 F6000 and box.cfg extrude_pos_x/y to 15/5, restarted, and reported proper positioning, successful DXC loading, printing and normal color changes.
- The packaged helper automates that exact coordinate-only edit using the individual printer saved profile. Offline tests cover the owner edit, custom values, preservation, idempotence, and invalid inputs. The helper itself has not been executed on a physical printer. Other unrelated pause motions and all prior validation limitations remain distinct.

## RC5.2 owner field verification — December 22, 2026
- U19 installed by one-time bootstrap; U20 downloaded and installed via Guppy,
  but inherited touchscreen descriptors prevented Guppy from reopening its input.
  The old output file became a self-copy loop. The owner recovered exact U20.
- U21 corrected descriptor inheritance and log separation, without touching
  printer functionality. The owner then reported the direct U21→U22 installation
  worked perfectly, including automatic display/mirror reconnection.
- The full RC5.2 package stages the exact same U22 worker and binary, and fixes
  the private-store ownership at fresh installation. The fresh combined installer
  and offline exact-baseline migration are host-verified, not independently
  fresh-installed on additional physical printers.

## RC5.3 / U23 owner field verification — December 22, 2026

- First real encrypted USB trial: 621.7 MiB, verified; two files changed during live capture, no special files omitted.
- U23 panel installed and reported working. Owner then ran a second backup directly from the panel: history lists 0.6 GiB and zero warnings; encrypted Fluidd export reported ready. Owner reported the workflow worked perfectly.
- The internal destination and physical restore have not been field-verified. The archive is not an atomic filesystem snapshot. No physical partition restore routine is included.
- RC5.3 bundles the same tested U23 UI and helpers; fresh full RC5.3 installation is exercised by local staging/tests, not a fresh physical reinstallation. All RC5.2 print-related routines remain unchanged.

## RC5.4 / U25 / USB R5 owner field verification — December 22, 2026

- Owner verified the U25 local branding migration after correcting the update directory to root:root, mode 0700. Original deranged barracuda splash and new labels worked on his physical printer.
- R5 native detection, validated image, update, and boot on the existing customized 2023 K1 Max with board CR4CU220812S12 passed. Exact media was automatically archived to a numbered .installed file. An older unrelated .old.img caused another prompt; after removing its .img extension and rebooting with the stick connected, the owner confirmed no update prompt and direct Sick Fish startup.
- R5 USB suite: 12 offline tests passed, including seeded activation, exact-image comparison, preserved archives, delayed mount, and bounded absent-mount wait. U25 core staging and branding tests passed previously. The original tested R5 kit serves as the baseline for the U26-only refresh; current wiki supersedes its development-era notes.
- No clean-stock physical first boot, physical restore, or additional hardware compatibility has been established. This is a public release candidate, not a vendor firmware or guarantee. Existing settings and validated native routines are retained.

## RC5.4 U26 updater rollup — December 23, 2026

- Owner confirmed U26 tested and running on his own K1 Max. The touchscreen binary and existing printer configuration are unchanged.
- Fresh full ZIP and embedded USB payload use the exact owner-tested U26 worker; offline staging tests verify installed worker and display binary hashes. No manual bootstrap is required for fresh installs.
- The refreshed R5 image is rebuilt against the original tested R5, with complete offline filesystem/metadata and native kernel/RTOS comparison. Physical validation applies to U26 on the existing printer and to the original R5 native update; the refreshed image and clean-stock provisioning have not been physically retested.
