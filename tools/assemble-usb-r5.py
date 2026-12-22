#!/usr/bin/env python3
"""Reassemble the exact owner-tested R5 development kit and U25 migration."""
from pathlib import Path
import argparse, hashlib, shutil, zipfile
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
    assemble(a.out,'Alliance-Barracuda-USB-Installer-Development-R5.zip',[PARTS/('R5-%02d.part'%i) for i in range(8)],'6b29482cd9962099554bb0d57367b57711744fcaf41b5929ebc3254c292781de')
    assemble(a.out,'Alliance-Sick-Fish-Branding-U25.zip',[PARTS/'U25-branding.zip'],'e8e3f316ea8155cf844de07e389ae7062854269e19dabd85fdb3c3ad7d7ce1af')
    shutil.copyfile(ROOT/'wiki/USB-Installation.md',a.out/'Alliance-USB-Installation-Guide.md')
if __name__=='__main__':main()
