#!/usr/bin/env python3
"""Exact U26 worker-only ownership correction; all other updater code unchanged."""
import ast
import hashlib

OLD = '4595d6fd66dfeed8a7c4480c9e73afb4ef7a4629106e5a8123f88f8c42b77ea9'
def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def once(raw, old, new):
    if raw.count(old) != 1:
        raise RuntimeError('Unrecognized U26 worker anchor')
    return raw.replace(old, new, 1)

REPAIR = b'''def secure_update_store(p):
    # Creality's native S51user chowns /usr/data to creality on every boot.
    # Restore only this updater-private directory, without following symlinks
    # or changing its contents or any other directory.
    if p.exists() or p.is_symlink():
        import pwd
        fd = os.open(str(p), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            st = os.fstat(fd)
            need(st.st_uid == 0 or st.st_uid == pwd.getpwnam('creality').pw_uid,
                 'Unexpected update store owner: '+str(p))
            if stat.S_IMODE(st.st_mode) != 0o700:
                os.fchmod(fd, 0o700)
            if st.st_uid != 0 or st.st_gid != 0:
                os.fchown(fd, 0, 0)
        finally:
            os.close(fd)
    secure_dir(p)
'''

def patch_worker(raw):
    if digest(raw) != OLD:
        raise RuntimeError('Exact U26 worker required')
    out = once(raw, b"VERSION='U26'\n", b"VERSION='U28'\n")
    out = once(out, b'def regular(p):\n', REPAIR + b'def regular(p):\n')
    out = once(out, b'secure_dir(RUN);secure_dir(STORE)', b'secure_dir(RUN);secure_update_store(STORE)')
    ast.parse(out.decode(), feature_version=(3, 8))
    compile(out, 'update-center.py', 'exec')
    return out
