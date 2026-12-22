#!/usr/bin/env python3
"""Build a deterministic release candidate archive; verify the source manifest."""
import argparse
import hashlib
from pathlib import Path
import zipfile

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(65536),b''):h.update(chunk)
    return h.hexdigest()

def members(root):
    for f in sorted(root.rglob('*')):
        rel=f.relative_to(root)
        if any(p in ('.git','__pycache__','dist','.pytest_cache','archive-parts') for p in rel.parts):continue
        if f.is_symlink():raise ValueError('Unexpected symlink: '+str(rel))
        if f.is_file():yield rel

def manifest(root):
    return ''.join(digest(root/p)+'  '+p.as_posix()+'\n' for p in members(root) if p.as_posix()!='SHA256SUMS')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--out',type=Path)
    p.add_argument('--write-manifest',action='store_true')
    a=p.parse_args();root=a.root.resolve()
    m=manifest(root)
    if a.write_manifest:(root/'SHA256SUMS').write_text(m)
    if (root/'SHA256SUMS').read_text()!=m:raise SystemExit('Manifest does not match complete tree')
    if a.out:
        out=a.out.resolve()
        if root in out.parents:raise SystemExit('Output must be outside release tree')
        out.parent.mkdir(parents=True,exist_ok=True)
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for rel in members(root):
                info=zipfile.ZipInfo('Alliance-K1Max-CFSC-Release-RC5/'+rel.as_posix(),(2026,12,21,0,0,0))
                info.create_system=3;info.external_attr=(root/rel).stat().st_mode<<16;info.compress_type=zipfile.ZIP_DEFLATED
                with z.open(info,'w') as dst,(root/rel).open('rb') as src:
                    for chunk in iter(lambda:src.read(65536),b''):dst.write(chunk)
        with zipfile.ZipFile(out) as z:
            if z.testzip():raise SystemExit('Archive CRC verification failed')
        print(digest(out),out)
if __name__=='__main__':main()
