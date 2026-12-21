#!/usr/bin/env python3
"""Run on a PC after building and validating an incremental release ZIP.
Example: python3 make-release-manifest.py U16 U17 K1Max-Guppy-Barracuda-U17.zip
Upload the generated madman-update.json alongside the exact ZIP as release assets."""
import hashlib,json,pathlib,re,sys
if len(sys.argv)!=4:raise SystemExit(__doc__)
base,tag,filename=sys.argv[1:]
for v in (base,tag):
    if not re.fullmatch(r'U[1-9]\d{0,3}',v):raise SystemExit('Use U-number tags')
if int(tag[1:])<=int(base[1:]):raise SystemExit('Release must be newer than base')
p=pathlib.Path(filename)
if p.name!='K1Max-Guppy-Barracuda-'+tag+'.zip' or not p.is_file():raise SystemExit('Expected exact package filename')
h=hashlib.sha256()
with p.open('rb') as f:
    for c in iter(lambda:f.read(128*1024),b''):h.update(c)
manifest={'schema':1,'product':'K1Max-CFS-C-Madman','kind':'incremental','base_version':base,'release':tag,'asset':p.name,'sha256':h.hexdigest()}
out=p.parent/'madman-update.json'
with out.open('x') as f:json.dump(manifest,f,indent=2);f.write('\n')
print('Created:',out)
