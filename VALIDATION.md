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
