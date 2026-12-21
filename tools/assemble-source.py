#!/usr/bin/env python3
"""Reconstruct the original, checksum-verified upstream archive from GitHub-sized blobs."""
from pathlib import Path
import hashlib,os,shutil,tempfile
root=Path(__file__).resolve().parents[1]
archive=root/'source/GuppyScreen-source.tar.gz'
rel=archive.relative_to(root).as_posix()
expected=next(line.split('  ',1)[0] for line in (root/'SHA256SUMS').read_text().splitlines() if line.endswith('  '+rel))
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(65536),b''):h.update(b)
    return h.hexdigest()
if archive.exists():
    if digest(archive)!=expected:raise SystemExit('Original source archive checksum mismatch')
    print('Source archive verified.')
else:
    parts=root/'source/archive-parts'
    files=[parts/('GuppyScreen-source.tar.gz.part-%02d'%i) for i in range(4)]
    if any(not f.is_file() or f.is_symlink() for f in files):raise SystemExit('Missing source archive part')
    fd,tmp=tempfile.mkstemp(prefix='.source-',dir=archive.parent)
    try:
        with os.fdopen(fd,'wb') as out:
            for f in files:
                with f.open('rb') as src:shutil.copyfileobj(src,out,65536)
        if digest(Path(tmp))!=expected:raise SystemExit('Reconstructed archive checksum mismatch')
        os.replace(tmp,archive)
        print('Source archive reconstructed and verified.')
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
