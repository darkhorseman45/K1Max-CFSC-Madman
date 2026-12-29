# RC5 validation — December 21, 2026

## RC5.5 / R6 owner verification — December 23, 2026

- Long multicolor print with Native Handoff R1 reported finishing without errors. Native backend SHA-256 `987fa2e3c499c759f522dc5abca001196437f47714cbeb6fe4b84b5a0f6021c2`; live object reports `native-stage7-r1`, factory_feed 4 and active DXC profile.
- Live Preview R1 passed host rendering and 293 actual G-code layer boundary tests. The installed binary hash `cbbf215ee60c4028aa28601e9e4fe7f6c97c0579e9ac556c414893ff93da1017` was confirmed after reboot; live shading across a complete new physical print has not been independently reported.
- Owner built and flashed R6 (SHA-256 `40976bb1db4332fc2b31e34340c252b40cfeef010b72f8e893f93effe16e1349`), passed native validation, booted p8, archived the USB file as .installed and automatically started Barracuda. Embedded release hash `9f0f6a132783b55fdcac79ec2483992911addf3390ce7f47b4fa4ad905cce498`.
- Existing installation retained U25; owner restored the exact embedded U26 worker, confirmed U26 installed and Check updates working. Klipper reported ready; available RAM 84,768 KiB and swap zero. Fresh-stock first boot remains offline-tested rather than physically verified.
- 36 prior offline staging/calibration/native USB regression tests passed. Stock native RTOS/kernel nodes unchanged; no additional configuration or feature changes. The uploaded owner-tested .img matched the exact SHA-256 and byte count; the final software and builder ZIPs retain the exact tested candidate bytes and embedded historical labels.


## Owner field verification

**Motherboard compatibility:** Physical **CR4CU220812S11** (2023 K1 Max with native CFS-C and DXC) is the owner-tested hardware. The `CR4CU220812S12` prefix in the native OTA image filename is the firmware package identifier, not proof of a physical S12 board. The reviewed firmware base is `K1MAX_V1.1.0.27.20260703`. Physical S12 boards and other revisions have not been validated by this project; do not assume compatibility. Check the PCB marking and release-specific validation before installing.
- Printer: **Creality K1 Max, 2023 model, physical CR4CU220812S11 motherboard**, CFS-C, DXC extruder. The owner confirms both passive and permanent root startup methods worked.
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
- R5 native detection, validated image, update, and boot on the existing customized 2023 K1 Max with physical motherboard CR4CU220812S11 passed. The S12 prefix belongs to the native OTA package identifier; it does not establish physical S12 compatibility. Exact media was automatically archived to a numbered .installed file. An older unrelated .old.img caused another prompt; after removing its .img extension and rebooting with the stick connected, the owner confirmed no update prompt and direct Sick Fish startup.
- R5 USB suite: 12 offline tests passed, including seeded activation, exact-image comparison, preserved archives, delayed mount, and bounded absent-mount wait. U25 core staging and branding tests passed previously. The original tested R5 kit serves as the baseline for the U26-only refresh; current wiki supersedes its development-era notes.
- No clean-stock physical first boot, physical restore, or additional hardware compatibility has been established. This is a public release candidate, not a vendor firmware or guarantee. Existing settings and validated native routines are retained.

## RC5.4 U26 updater rollup — December 23, 2026

- Owner confirmed U26 tested and running on his own K1 Max. The touchscreen binary and existing printer configuration are unchanged.
- Fresh full ZIP and embedded USB payload use the exact owner-tested U26 worker; offline staging tests verify installed worker and display binary hashes. No manual bootstrap is required for fresh installs.
- The refreshed R5 image is rebuilt against the original tested R5, with complete offline filesystem/metadata and native kernel/RTOS comparison. Physical validation applies to U26 on the existing printer and to the original R5 native update; the refreshed image and clean-stock provisioning have not been physically retested.
