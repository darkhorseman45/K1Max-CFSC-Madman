#!/usr/bin/env python3
"""Reassemble the exact owner-tested R5 development kit and U25 migration."""
from pathlib import Path
import argparse, hashlib, shutil, zipfile, tempfile
from importlib.machinery import SourceFileLoader
ROOT=Path(__file__).resolve().parents[1]
PARTS=ROOT/'usb-installer/archive-parts'
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for data in iter(lambda:f.read(65536),b''): h.update(data)
    return h.hexdigest()
def assemble(out, name, pieces, expected):
    dest=out/name
    with dest.open('xb') as f:
        for piece in pieces:
            with piece.open('rb') as src:shutil.copyfileobj(src,f,65536)
    if digest(dest)!=expected:raise SystemExit('Archive checksum mismatch: '+name)
    with zipfile.ZipFile(dest) as z:
        if z.testzip():raise SystemExit('Archive CRC mismatch: '+name)
    (out/(name+'.sha256')).write_text(expected+'  '+name+'\n')
    print('PASS:',name)
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    rollup=SourceFileLoader('rollup',str(ROOT/'tools/rollup-rc54-u26.py')).load_module()
    with tempfile.TemporaryDirectory() as temp:
        t=Path(temp)
        name='Alliance-Barracuda-USB-Installer-Development-R5.zip'
        assemble(t,name,[PARTS/('R5-%02d.part'%i) for i in range(8)],rollup.KIT)
        rollup.make_kit(t/name,a.out/name,(ROOT/'addons/sick-fish-brand/update-center.py').read_bytes(),t)
        (a.out/(name+'.sha256')).write_text(digest(a.out/name)+'  '+name+'\n')
    assemble(a.out,'Alliance-Sick-Fish-Branding-U25.zip',[PARTS/'U25-branding.zip'],'e8e3f316ea8155cf844de07e389ae7062854269e19dabd85fdb3c3ad7d7ce1af')
    shutil.copyfile(ROOT/'wiki/USB-Installation.md',a.out/'Alliance-USB-Installation-Guide.md')
if __name__=='__main__':main()
