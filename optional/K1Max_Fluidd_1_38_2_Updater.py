#!/usr/bin/env python3
"""K1 Max Fluidd-only upgrade: check, install, status, restore, self-test.

Run as root with the printer idle. No service restarts or hardware commands.
Requires the official v1.38.2 fluidd.zip staged as /usr/data/fluidd-v1.38.2.zip.
The old v1.37.6 fluidd.zip in the web root is deliberately preserved.
"""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

ROOT = Path("/usr/data/fluidd")
NEW = Path("/usr/data/fluidd-v1.38.2.zip")
TX = Path("/usr/data/.fluidd-upgrade-v1.38.2")
OLD_VERSION = "v1.37.6"
NEW_VERSION = "v1.38.2"
BLOCK = (b'<!-- BEGIN GUPPY_SCREEN_MIRROR -->\n'
         b'<link rel="stylesheet" href="/guppy-screen-link.css">\n'
         b'<script defer src="/guppy-screen-link.js"></script>\n'
         b'<!-- END GUPPY_SCREEN_MIRROR -->\n\n')
REQUIRED = {"index.html", "release_info.json", "config.json"}
MAX_UNPACKED = 100 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_path(root, name):
    p = PurePosixPath(name)
    require(name and not p.is_absolute() and "\\" not in name
            and all(c not in ("", ".", "..") for c in name.split("/")),
            "Unsafe archive path: " + name)
    require(root.is_dir() and not root.is_symlink(), "Unsafe root: " + str(root))
    target = root
    for part in p.parts:
        target = target / part
        require(not target.is_symlink(), "Symlink in path: " + str(target))
        if target != root / name and target.exists():
            require(target.is_dir(), "Non-directory ancestor: " + str(target))
    return target


def file_bytes(p):
    require(p.is_file() and not p.is_symlink(), "Not a regular file: " + str(p))
    return p.read_bytes()


def current_hash(p):
    if not p.exists() and not p.is_symlink():
        return None
    return digest(file_bytes(p))


def metadata(data, version):
    obj = json.loads(data.decode("utf-8"))
    require(obj.get("project_name") == "fluidd" and
            obj.get("project_owner") == "fluidd-core" and
            obj.get("version") == version, "Wrong Fluidd release metadata: " + str(obj))


def zip_entries(z):
    entries = {}
    dirs = set()
    total = 0
    for zi in z.infolist():
        name = zi.filename.rstrip("/") if zi.is_dir() else zi.filename
        path = PurePosixPath(name)
        require(name and not path.is_absolute() and "\\" not in name
                and all(c not in ("", ".", "..") for c in name.split("/")),
                "Unsafe ZIP member: " + name)
        kind = stat.S_IFMT(zi.external_attr >> 16)
        require(kind in (0, stat.S_IFDIR if zi.is_dir() else stat.S_IFREG),
                "Non-regular ZIP member: " + name)
        require(name not in entries and name not in dirs,
                "Duplicate ZIP member: " + name)
        if zi.is_dir():
            dirs.add(name)
            continue
        entries[name] = zi
        total += zi.file_size
    require(total <= MAX_UNPACKED, "Archive exceeds 100 MiB unpacked limit")
    require(REQUIRED <= set(entries), "Not a complete Fluidd distribution")
    require(any(n.startswith("assets/") for n in entries), "No Fluidd assets")
    for name in list(entries) + list(dirs):
        for parent in PurePosixPath(name).parents:
            require(str(parent) not in entries, "Conflicting archive paths: " + name)
    return entries


def merge_index(raw):
    require(raw.count(b"</head>") == 1 and b"GUPPY_SCREEN_MIRROR" not in raw
            and b"guppy-screen-link" not in raw, "Unsupported index.html layout")
    return raw.replace(b"</head>", BLOCK + b"</head>", 1)


def read_new(z, name):
    raw = z.read(name)  # Also validates ZIP CRC.
    return merge_index(raw) if name == "index.html" else raw


def printer_idle():
    url = ("http://127.0.0.1:7125/printer/objects/query?"
           "print_stats&virtual_sdcard&idle_timeout")
    try:
        with urllib.request.urlopen(url, timeout=8) as response:
            status = json.load(response)["result"]["status"]
        require(status["print_stats"]["state"] in ("standby", "complete", "cancelled")
                and status["virtual_sdcard"]["is_active"] is False
                and status["idle_timeout"]["state"].lower() in ("idle", "ready"),
                "Printer must be idle, not printing or paused: " + str(status))
    except Exception as exc:
        raise RuntimeError("Printer idle verification failed: " + str(exc))


def plan(root, new):
    old = safe_path(root, "fluidd.zip")
    require(new.is_file() and not new.is_symlink(), "New ZIP is missing: " + str(new))
    with zipfile.ZipFile(old) as a, zipfile.ZipFile(new) as b:
        ae, be = zip_entries(a), zip_entries(b)
        metadata(a.read("release_info.json"), OLD_VERSION)
        metadata(b.read("release_info.json"), NEW_VERSION)
        metadata(file_bytes(safe_path(root, "release_info.json")), OLD_VERSION)
        for name in ae:
            raw = a.read(name)
            expected = merge_index(raw) if name == "index.html" else raw
            require(file_bytes(safe_path(root, name)) == expected,
                    "Unexpected change in original release file: " + name)
        for custom in ("guppy-screen-link.css", "guppy-screen-link.js"):
            require(file_bytes(safe_path(root, custom)), "Missing Guppy file: " + custom)
        result = []
        for name in sorted(be):
            p = safe_path(root, name)
            # Existing non-stock files are never overwritten.
            require(name in ae or not p.exists(), "Custom path collision: " + name)
            require(name in ae or name.startswith(("assets/", "img/"))
                    or ("/" not in name and p.suffix.lower() in
                        {".js", ".css", ".html", ".json", ".txt", ".ico",
                         ".svg", ".webmanifest", ".png", ".webp", ".map"}),
                    "Unrecognized new release path: " + name)
            new_hash = digest(read_new(b, name))
            old_hash = current_hash(p)
            if old_hash == new_hash:
                continue
            item = {"path": name, "old": old_hash, "new": new_hash}
            if old_hash is not None:
                st = p.stat()
                item.update(uid=st.st_uid, gid=st.st_gid, mode=stat.S_IMODE(st.st_mode),
                            mtime_ns=st.st_mtime_ns, atime_ns=st.st_atime_ns)
            result.append(item)
        require(any(x["path"] == "index.html" for x in result),
                "Update does not replace index.html")
        return result


def atomic_write(path, data, uid, gid, mode, times=None):
    fd, temp = tempfile.mkstemp(prefix=".fluidd-update-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fchown(f.fileno(), uid, gid)
            os.fchmod(f.fileno(), mode)
            os.fsync(f.fileno())
        if times is not None:
            os.utime(temp, ns=times)
        os.replace(temp, path)
        dfd = os.open(str(path.parent), os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def ensure_parents(root, name):
    target = safe_path(root, name)
    st = root.stat()
    for p in reversed(target.parents):
        if p == root or root not in p.parents:
            continue
        if not p.exists():
            p.mkdir(mode=0o755)
            os.chown(str(p), st.st_uid, st.st_gid)
        require(p.is_dir() and not p.is_symlink(), "Unsafe parent: " + str(p))
    return target


def write_state(tx, name, data):
    atomic_write(tx / name, json.dumps(data, indent=2).encode("utf-8"),
                 os.geteuid(), os.getegid(), 0o600)


def ordering(items, restoring=False):
    # Keep old/new hashed bundles available; publish index last.
    # Restore index before deleting new-only assets, which might still be in
    # use by cached tabs. Restore only files with verified transaction hashes.
    return sorted(items, key=lambda v: (v["path"] == "index.html", v["path"]))


def check(root, new):
    items = plan(root, new)
    print("PASS: original v1.37.6 files match, including the exact Guppy patch")
    print("PASS: new v1.38.2 ZIP metadata, paths and CRC checks")
    print("New archive SHA-256:", digest(file_bytes(new)))
    print("Files to replace:", sum(x["old"] is not None for x in items))
    print("New release files:", sum(x["old"] is None for x in items))
    print("Custom files and unused old assets are not touched.")
    return items


def install(root, new, tx, idle=printer_idle):
    idle()
    require(not tx.exists() and not tx.is_symlink(),
            "A backup transaction already exists. Run status or restore first.")
    items = check(root, new)
    require(shutil.disk_usage(str(root)).free >= 150 * 1024 * 1024,
            "At least 150 MiB of free space required")
    tx.mkdir(mode=0o700)
    os.chmod(str(tx), 0o700)
    originals = tx / "originals"
    originals.mkdir(mode=0o700)
    payload = tx / "new"
    payload.mkdir(mode=0o700)
    print("Creating full Fluidd directory backup; no changes to live files yet.", flush=True)
    backup = tx / "fluidd-before.tar.gz"
    with tarfile.open(str(backup), "w:gz", compresslevel=3, dereference=False) as tar:
        tar.add(str(root), arcname="fluidd")
    os.chmod(str(backup), 0o600)
    # Test archive readability before proceeding.
    with tarfile.open(str(backup), "r:gz") as tar:
        require(tar.getmember("fluidd/index.html").isfile(), "Invalid full backup")
    with zipfile.ZipFile(new) as z:
        for item in items:
            name = item["path"]
            p = safe_path(root, name)
            require(current_hash(p) == item["old"], "Live file changed: " + name)
            if item["old"] is not None:
                dst = ensure_parents(originals, name)
                dst.write_bytes(file_bytes(p))
                require(current_hash(dst) == item["old"], "Backup mismatch: " + name)
            data = read_new(z, name)
            require(digest(data) == item["new"], "New ZIP changed: " + name)
            ensure_parents(payload, name).write_bytes(data)
    # Manifest is durable before any live write.
    write_state(tx, "manifest.json", {"source": OLD_VERSION, "target": NEW_VERSION,
                                     "files": items})
    write_state(tx, "state.json", {"state": "prepared"})
    idle()
    write_state(tx, "state.json", {"state": "installing"})
    st = root.stat()
    for item in ordering(items):
        name = item["path"]
        p = ensure_parents(root, name)
        require(current_hash(p) == item["old"], "Live file changed: " + name)
        data = file_bytes(safe_path(payload, name))
        require(digest(data) == item["new"], "Staged payload changed: " + name)
        atomic_write(p, data, item.get("uid", st.st_uid), item.get("gid", st.st_gid),
                     item.get("mode", 0o644))
    for item in items:
        require(current_hash(safe_path(root, item["path"])) == item["new"],
                "Installed checksum mismatch: " + item["path"])
    write_state(tx, "state.json", {"state": "installed"})
    print("PASS: Fluidd upgraded to " + NEW_VERSION)
    print("Backup:", backup)
    print("Guppy integration preserved. No Klipper, Moonraker or nginx restart.")
    print("Hard-refresh Fluidd in your browser (Ctrl+F5).")


def restore(root, tx, idle=printer_idle):
    idle()
    require(tx.is_dir() and not tx.is_symlink(), "No upgrade backup found")
    manifest = json.loads(file_bytes(tx / "manifest.json").decode("utf-8"))
    require(manifest["source"] == OLD_VERSION and manifest["target"] == NEW_VERSION,
            "Unexpected backup version")
    items = manifest["files"]
    originals = tx / "originals"
    for item in items:
        name = item["path"]
        p = safe_path(root, name)
        require(current_hash(p) in (item["old"], item["new"]),
                "Refusing to overwrite later modification: " + name)
        if item["old"] is not None:
            require(current_hash(safe_path(originals, name)) == item["old"],
                    "Original backup corrupted: " + name)
    write_state(tx, "state.json", {"state": "restoring"})
    for item in ordering([i for i in items if i["old"] is not None]):
        name = item["path"]
        p = safe_path(root, name)
        require(current_hash(p) in (item["old"], item["new"]),
                "Live file changed: " + name)
        if current_hash(p) != item["old"]:
            atomic_write(p, file_bytes(safe_path(originals, name)),
                         item["uid"], item["gid"], item["mode"],
                         (item["atime_ns"], item["mtime_ns"]))
    # Old UI is now published. Remove only unmodified new-only release files.
    for item in items:
        if item["old"] is None:
            p = safe_path(root, item["path"])
            if p.exists():
                require(current_hash(p) == item["new"], "Live file changed: " + item["path"])
                p.unlink()
    write_state(tx, "state.json", {"state": "restored"})
    print("PASS: Fluidd restored to " + OLD_VERSION + "; backup retained.")


def status(root, tx):
    print(file_bytes(safe_path(root, "release_info.json")).decode())
    print("Guppy link present:", BLOCK in file_bytes(safe_path(root, "index.html")))
    print("Guppy CSS and JS exist:", all(safe_path(root, n).is_file() for n in
          ("guppy-screen-link.css", "guppy-screen-link.js")))
    if (tx / "state.json").is_file():
        print("Transaction:", file_bytes(tx / "state.json").decode())
    elif tx.exists():
        print("Transaction directory exists but no state recorded; inspect before retry.")
    else:
        print("No update transaction yet.")


def self_test():
    def make_zip(zpath, version, asset, extra=None):
        files = {"release_info.json": json.dumps({"project_name": "fluidd",
                 "project_owner": "fluidd-core", "version": version}).encode(),
                 "config.json": b"{}", "index.html": ("<html><head><script src='assets/"
                 + asset + "'></script></head></html>\n").encode(),
                 "assets/" + asset: b"console.log('test');"}
        files.update(extra or {})
        with zipfile.ZipFile(zpath, "w") as z:
            for name, data in files.items():
                z.writestr(name, data)
        return files

    def fails(fn):
        try:
            fn()
        except (RuntimeError, ValueError, OSError):
            return
        raise AssertionError("Expected refusal")

    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        root = base / "fluidd"
        root.mkdir()
        new = base / "new.zip"
        tx = base / "backup"
        old_files = make_zip(root / "fluidd.zip", OLD_VERSION, "old.js")
        for n, data in old_files.items():
            ensure_parents(root, n).write_bytes(merge_index(data) if n == "index.html" else data)
        customs = {"guppy-screen-link.css": b"custom css",
                   "guppy-screen-link.js": b"custom js",
                   "nginx/custom.conf": b"nginx config",
                   "webcam_bridge.py": b"camera bridge", "webcams.json": b"{}",
                   "start-fluidd.sh": b"custom startup"}
        for n, data in customs.items():
            ensure_parents(root, n).write_bytes(data)
        make_zip(new, NEW_VERSION, "new.js")
        original_index = (root / "index.html").read_bytes()
        (root / "index.html").write_bytes(b"unexpected")
        fails(lambda: plan(root, new))
        (root / "index.html").write_bytes(original_index)
        make_zip(new, NEW_VERSION, "new.js", {"webcams.json": b"bad"})
        fails(lambda: plan(root, new))
        make_zip(new, NEW_VERSION, "new.js", {"../escape": b"bad"})
        fails(lambda: plan(root, new))
        make_zip(new, NEW_VERSION, "new.js")
        fails(lambda: install(root, new, tx, idle=lambda: require(False, "printing")))
        require(not tx.exists(), "Idle rejection created transaction")
        before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        install(root, new, tx, idle=lambda: None)
        require(json.loads((root / "release_info.json").read_text())["version"] == NEW_VERSION,
                "Upgrade version check failed")
        require(BLOCK in (root / "index.html").read_bytes(), "Guppy block was lost")
        for n, data in customs.items():
            require((root / n).read_bytes() == data, "Custom file changed")
        require((root / "assets/old.js").is_file(), "Old asset was lost")
        changed = root / "assets/new.js"
        saved = changed.read_bytes()
        changed.write_bytes(b"later edit")
        fails(lambda: restore(root, tx, idle=lambda: None))
        changed.write_bytes(saved)
        restore(root, tx, idle=lambda: None)
        after = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        require(before == after, "Rollback did not restore exact file bytes")
    print("PASS: mocked installation, idle refusal, unknown edit refusal,")
    print("custom collision refusal, ZIP traversal refusal, and exact rollback.")
    print("No printer hardware or services accessed.")


def main():
    command = sys.argv[1] if len(sys.argv) == 2 else ""
    if command == "self-test":
        self_test()
    elif command == "check":
        check(ROOT, NEW)
    elif command == "status":
        status(ROOT, TX)
    elif command in ("install", "restore"):
        require(os.geteuid() == 0, "Run this command as root")
        if command == "install":
            install(ROOT, NEW, TX)
        else:
            restore(ROOT, TX)
    else:
        print("Usage: python3 " + sys.argv[0] + " check|install|status|restore|self-test")
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("STOP:", str(exc), file=sys.stderr)
        print("If an update was interrupted, keep the backup and run status.", file=sys.stderr)
        sys.exit(1)
