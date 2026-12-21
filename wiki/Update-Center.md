# Update Center

[Wiki Home](Home.md)

![Update Center](../source/barracuda-u17/previews/37-update-center.png)

## User operation
System > Update Center shows the installed U-number. Select Check for updates to query the configured repository. The independent Fluidd update checks the upstream release, verifies its archive, stages the new web UI, applies Alliance integration assets, validates and rolls back on failure. Repair integration restores the saved header/button/mirror link assets. The native Creality API is not interchangeable with arbitrary upstream Moonraker: the panel will not blindly replace it. Preserve the camera bridge and existing printer configuration.

For Guppy, the existing GUI Download update action verifies and stages a compatible incremental release. RC4 also includes a transactional installer, invoked explicitly while idle:

```sh
cd /usr/data/Alliance-K1Max-CFSC-Release-RC4
sh install.sh update-check
sh install.sh update
# rollback if needed:
sh install.sh update-restore
```

No automatic firmware, motion, CFS, Wi-Fi or configuration changes. The installer accepts only a direct version transition with exact old and new SHA-256 records for guppyscreen, binary.sha256 and update-center.py. It validates the GitHub asset digest, archive plan and file checksums, backs up, stops the GUI, installs, restarts and verifies. If interrupted, recover using the transaction journal and exact backup; do not overwrite later manual changes. This is an operator-initiated UI update, not an unattended background upgrade.

## Private testing and publication
The repository is private until field validation is complete. Unauthenticated printer checks cannot fetch private releases. No token is shipped or stored on the printers. During testing transfer the verified ZIP over trusted SSH. Once the owner explicitly approves a public release, use the already configured GitHub endpoint and publish a reviewed stable U-number release with matching manifest. A draft or prerelease isn't offered as a stable automatic update.

## Maintainers
Run offline tests, review the native compatibility matrix, complete physical validation, and use the release build workflow. Build an incremental asset from two reviewed payload directories containing guppyscreen, binary.sha256 and update-center.py:

```sh
python3 tools/make-ui-update.py --old OLD --new NEW --base U17 --tag U18 --out dist/incremental
```

U18 is an example future version, not a released build. The output includes the ZIP and madman-update.json. Do not edit an existing stable release in place; use a new U-number and direct compatible base. A full RC zip is not an incremental GUI update. Keep both archive/manifest together and publish only after validation. Private drafts remain manual. See [validation](../VALIDATION.md).
