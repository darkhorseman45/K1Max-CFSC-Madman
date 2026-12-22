# U21 — direct GUI restart fix (owner test)
One-time worker-only bootstrap from the exact U19/U20 English-preview
build after the interrupted transaction is recovered. Install the verified
install-u21.py using the existing Python GitHub downloader. It replaces only
the update helper, releases inherited touchscreen descriptors for future
updates, and separates updater logs from the framebuffer startup log.
No restart, printer configuration, or CFS-C changes.
See [test guide](https://github.com/darkhorseman45/K1Max-CFSC-Madman/blob/direct-ui-update-test/updates/direct-restart/README.md).
