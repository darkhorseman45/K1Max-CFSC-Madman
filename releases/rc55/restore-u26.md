# Restore the exact already-approved U26 updater on an existing R6 installation

**Only if you are already booted into R6 and the installed worker is the exact U25 file.** Fresh RC5.5 installs stage U26 directly; no bootstrap is needed. If U26 is already installed, leave it alone. This procedure was run by the owner after installing R6 on his previously customized printer. It does not reflash firmware, change Klipper, alter the GUI binary or edit hardware settings.

While the printer is idle, use root SSH:

```sh
python3 -B - <<'PY'
import os
import stat
import fcntl
import hashlib
import zipfile
from pathlib import Path
from importlib.machinery import SourceFileLoader

p = Path('/usr/data/GuppyScreen-CFS-C-FB1-Boot/update-center-tool/update-center.py')
d = p.parent / 'update-center'
OLD = '5435d6ae8aa762d5f987398d99600941e85d9f3c7806cfeec773126a563d89e1'
NEW = '4595d6fd66dfeed8a7c4480c9e73afb4ef7a4629106e5a8123f88f8c42b77ea9'

assert os.geteuid() == 0
assert p.is_file() and not p.is_symlink()
assert not p.parent.is_symlink()
assert hashlib.sha256(p.read_bytes()).hexdigest() == OLD

w = SourceFileLoader('updater', str(p)).load_module()

with zipfile.ZipFile('/usr/deplibs/alliance-usb/release.zip') as z:
    new = z.read('Alliance-K1Max-CFSC-Release-RC5/addons/sick-fish-brand/update-center.py')

assert hashlib.sha256(new).hexdigest() == NEW
compile(new, str(p), 'exec')

w.secure_dir(w.RUN)
with (w.RUN / 'worker.lock').open('a') as lock:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    w.idle()

    fd = os.open(str(d), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fchown(fd, 0, 0)
        os.fchmod(fd, 0o700)
    finally:
        os.close(fd)
    w.secure_dir(d)

    journal = w.ui_status_file(w)
    if journal.exists():
        assert w.json_file(journal)['state'] in ('installed', 'restored')

    assert w.sha(p) == OLD
    backup = d / 'update-center-before-U26-restore.py'
    if backup.exists():
        assert w.sha(backup) == OLD
    else:
        w.atomic(backup, p.read_bytes())

    meta = p.stat()
    w.atomic(p, new, stat.S_IMODE(meta.st_mode),
             (meta.st_uid, meta.st_gid))
    assert w.sha(p) == NEW

print('PASS: U26 restored successfully')
PY
grep '^VERSION=' /usr/data/GuppyScreen-CFS-C-FB1-Boot/update-center-tool/update-center.py
```

Expected: `VERSION='U26'`. Open Sick Fish Barracuda → System → Update Center → Check updates. No reboot or Klipper restart is needed. If any preflight check fails, do not override it. Existing backups and calibration remain untouched.
