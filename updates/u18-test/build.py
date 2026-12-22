#!/usr/bin/env python3
"""Build the U18 transport/rollback test against the owner's exact English preview U17."""
import argparse
import importlib.util
import pathlib
import shutil
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

P = pathlib.Path
ROOT = P(__file__).resolve().parents[2]
EXPECTED = {
    "guppyscreen": "51ca30604cd477d25a3504ca440c06826b58b4f6fccdd90c89a6241c4f98a6c1",
    "binary.sha256": "2db3c7b66c7faeeabd6472999b934638e796f2d170b62bc7f71ed3aa58eeb6ef",
    "update-center.py": "3904b6cf4526d8a50442aff6b4196dabb866b7199760cc4741a8e397f5c3d9a0",
}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build(out):
    make = load("make_ui_update", ROOT/"tools/make-ui-update.py")
    auto = load("auto_update", ROOT/"runtime/auto-update.py")
    with tempfile.TemporaryDirectory() as work:
        work = P(work)
        old, new, store = [work/n for n in ("old", "new", "store")]
        for d in (old, new, store):
            d.mkdir()
        shutil.copy2(ROOT/"addons/print-preview/guppyscreen-english", old/"guppyscreen")
        (old/"binary.sha256").write_text(EXPECTED["guppyscreen"]+"  guppyscreen\n")
        shutil.copy2(ROOT/"payload/guppy/update-center-tool/update-center.py", old/"update-center.py")
        assert {n:make.sha(old/n) for n in make.NAMES} == EXPECTED, "Exact installed baseline mismatch"
        for n in make.NAMES:
            shutil.copy2(old/n, new/n)
        raw = (old/"update-center.py").read_bytes()
        assert raw.count(b"VERSION='U17'\n") == 1
        (new/"update-center.py").write_bytes(raw.replace(b"VERSION='U17'\n", b"VERSION='U18'\n", 1))
        assert (new/"update-center.py").read_bytes().replace(b"VERSION='U18'\n", b"VERSION='U17'\n", 1) == raw
        assert make.sha(new/"guppyscreen") == EXPECTED["guppyscreen"]
        assert make.sha(new/"binary.sha256") == EXPECTED["binary.sha256"]
        asset = make.make(old, new, "U17", "U18", out)
        # Real release bytes and plan, but only temporary paths and mocked GUI lifecycle.
        import json, zipfile
        with zipfile.ZipFile(asset) as z:
            plan = auto.validate(z,"U17","U18")
            assert {n:h["old"] for n,h in plan.items()} == EXPECTED
            assert all(plan[n]["new"] == plan[n]["old"] for n in ("guppyscreen","binary.sha256"))
        worker = SimpleNamespace(STORE=store, VERSION="U17", idle=lambda:None,
                                 fsync_dir=lambda p:None,
                                 atomic_json=lambda p,v:p.write_text(json.dumps(v)),
                                 json_file=lambda p:json.loads(p.read_text()))
        paths = {n:old/n for n in make.NAMES}
        with patch.multiple(auto, FILES=paths, stop=lambda w:None, start=lambda w:None):
            auto.apply(worker, asset, "U18")
            assert all(make.sha(paths[n]) == make.sha(new/n) for n in make.NAMES)
            auto.restore(worker)
            assert {n:make.sha(paths[n]) for n in make.NAMES} == EXPECTED
        print("PASS: exact U17 baseline, version-only helper diff, real package validation, mocked transaction and rollback")
        print("Updated helper SHA-256:", make.sha(new/"update-center.py"))
        print("Archive SHA-256:", make.sha(asset))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=P)
    build(p.parse_args().out)
