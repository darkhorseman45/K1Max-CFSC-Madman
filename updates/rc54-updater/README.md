# RC5.4 Update Center compatibility

## RC5.4 / U25 — one-time Update Center compatibility fix (U26)

The original U25 worker expects a U-number for GitHub's latest release, so it cannot discover RC5.4. The [U26 compatibility release](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/U26) separates full RC releases from directly compatible U-series updates. RC5.4 remains the latest full distribution.

On an exact U25 installation, while the printer is idle, paste this once into root SSH (PuTTY). The bootstrap verifies the downloaded SHA-256, exact installed worker and unchanged display binary, and backs up the worker. It does not restart the display or change any printer settings.

```sh
python3 -B - <<'PY'
from importlib.machinery import SourceFileLoader
from pathlib import Path
import subprocess
w = SourceFileLoader('updater', '/usr/data/GuppyScreen-CFS-C-FB1-Boot/update-center-tool/update-center.py').load_module()
r = w.release(w.REPO, 'U26')
a = w.asset(r, 'install-rc54-updater.py')
expected = 'f68ea8e47955920aecfac41d0fcc1a8d23b14e4ae4808db4d450bdf6db8c8c33'
if a[1] != expected:
    raise RuntimeError('Checksum mismatch')
p = Path('/usr/data/install-rc54-updater.py')
w.fetch_asset(a, p, print)
if w.sha(p) != expected:
    raise RuntimeError('Checksum mismatch')
subprocess.check_call(['/usr/bin/python3', '-B', str(p)])
PY
```

Now open **System > Update Center > Check updates > Install update (U26)** and confirm. The display and mirror restart; after reconnecting, check again. The panel should show U26 installed and RC5.4 available as the latest complete release, with no compatible incremental update pending. RC firmware images are never automatically installed by this action. Subsequent compatible U-series updates can be installed entirely from the screen.

The R5 USB image and RC5.4 full ZIP remain byte-for-byte unchanged. Their original U25 worker needs this one-time fix. Six offline tests passed; physical U26 validation remains pending. No cutter, feed, Z offset, purge, Fluidd, network, firmware or other panel changes.

