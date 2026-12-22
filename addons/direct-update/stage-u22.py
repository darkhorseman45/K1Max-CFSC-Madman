#!/usr/bin/env python3
"""Reconstruct the owner-tested U22 from the included English-preview binary.

No machine instructions are changed. Keeps the historical U17 payload for
legacy upgrade tools, and avoids duplicating another 7 MiB ELF in the archive.
"""
import hashlib, os, pathlib, shutil, stat
P=pathlib.Path
ROOT=P(__file__).resolve().parents[2]
PREVIEW='51ca30604cd477d25a3504ca440c06826b58b4f6fccdd90c89a6241c4f98a6c1'
BINARY='edaccc265403d4630057ccad1321172ff46f90786fbc6852dae62268563bc077'
CHECKSUM='dad18314bd6ae7318717b99ac0d3f93460a9e0e5545e204415623d3907d02b1a'
WORKER='de133dfa22bd7b404dae76a96d63927b2a7cfb62a926cf6c4f9ca7cc6583aa4b'
LITERALS=(
    (6222712,b'Download update',b'Install update'),
    (6223712,b'Download Alliance update?',b'Install Alliance update?'),
    (6223740,b'Download and checksum-verify the compatible release package. Follow its guide to install; no downloaded scripts run automatically.',
     b'Download, verify and install the Guppy update? Printer must be idle. Only Guppy restarts; Klipper is untouched.'),
)
def need(x,msg):
    if not x:raise RuntimeError(msg)
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for data in iter(lambda:f.read(65536),b''):h.update(data)
    return h.hexdigest()
def build(dest):
    """Write three files in a new/staging-only directory, never in a live install."""
    dest=P(dest)
    need(dest.is_dir() and not dest.is_symlink(),'Expected staging directory')
    old=ROOT/'addons/print-preview/guppyscreen-english'
    worker=ROOT/'addons/direct-update/update-center-u22.py'
    need(sha(old)==PREVIEW and sha(worker)==WORKER,'Unexpected U22 source')
    for n in ('guppyscreen','binary.sha256','update-center.py'):
        need(not (dest/n).exists() and not (dest/n).is_symlink(),'Staging destination already contains '+n)
    exe=dest/'guppyscreen'
    with old.open('rb') as src,exe.open('xb') as out:shutil.copyfileobj(src,out,65536)
    with exe.open('r+b') as f:
        for offset,before,after in LITERALS:
            f.seek(offset);need(f.read(len(before)+1)==before+b'\0','Unexpected string offset')
            f.seek(offset);f.write(after.ljust(len(before),b'\0'))
    need(sha(exe)==BINARY,'U22 reconstructed binary hash mismatch')
    exe.chmod(0o755)
    (dest/'binary.sha256').write_text(BINARY+'  guppyscreen\n')
    shutil.copyfile(worker,dest/'update-center.py')
    need(sha(dest/'binary.sha256')==CHECKSUM and sha(dest/'update-center.py')==WORKER,'U22 staging mismatch')

def fresh(guppy,fluidd):
    """Called only within fresh installer rollback scope; no service changes."""
    guppy=P(guppy);fluidd=P(fluidd)
    import tempfile
    with tempfile.TemporaryDirectory(prefix='u22-',dir=str(guppy)) as tmp:
        d=P(tmp);build(d)
        for n,target in [('guppyscreen',guppy/'guppyscreen'),
                         ('binary.sha256',guppy/'binary.sha256'),
                         ('update-center.py',guppy/'update-center-tool/update-center.py')]:
            os.replace(d/n,target)
            target.chmod(0o755 if n=='guppyscreen' else 0o644)
    # Apply the same reviewed English display-only JS suffix as the owner.
    suffix=b'\n'+(ROOT/'addons/english-console/source/english-console.js').read_bytes()
    for p in (fluidd/'guppy-screen-link.js',guppy/'update-center-tool/patches/guppy-screen-link.js'):
        need(p.is_file() and not p.is_symlink() and b'BEGIN ALLIANCE_CFS_ENGLISH_V1' not in p.read_bytes(),'Unexpected translation state')
        with p.open('ab') as f:f.write(suffix)
    # Correct the private directory on first installation, before any worker runs.
    store=guppy/'update-center-tool/update-center'
    store.mkdir(mode=0o700)
    os.chown(store,0,0);store.chmod(0o700)
    print('PASS: exact U22 Guppy; English preview and private update directory staged.')
