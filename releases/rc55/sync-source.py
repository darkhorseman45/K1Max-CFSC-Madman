#!/usr/bin/env python3
"""Publish exact source changes from approved RC5.5 archives, no other runtime changes."""
import hashlib,pathlib,shutil,sys,zipfile
P=pathlib.Path
out,repo=map(P,sys.argv[1:]); assets=out/'assets'
release='Alliance-K1Max-CFSC-Release-RC5/'
kit='Alliance-USB-Installer-Development-R5/'
source=[
 'payload/backend/cfsc_calibration.py',
 'addons/sick-fish-brand/brand.py',
 'addons/sick-fish-brand/guppyscreen',
 'addons/native-handoff-r1/Alliance-CFSC-Native-Handoff-R1.py',
 'addons/native-handoff-r1/README.md',
 'source/live-preview-r1/README.txt',
 'source/live-preview-r1/source-overlay/src/live_preview_layers.h',
 'source/live-preview-r1/source-overlay/src/print_status_panel.cpp',
 'source/live-preview-r1/tests/index-test.cpp',
 'source/live-preview-r1/tests/test.log',
 'source/live-preview-r1/tests/test_preview.cpp',
 'tests/test_staging.py',
]
changed=set()
def write(n,data):
 p=repo/n;p.parent.mkdir(parents=True,exist_ok=True)
 p.write_bytes(data);changed.add(n)
with zipfile.ZipFile(assets/'Alliance-K1Max-CFSC-Release-RC5.5.zip') as z:
 for n in source:write(n,z.read(release+n))
 # U26 was already published and is intentionally not replaced or modified.
 assert (repo/'addons/sick-fish-brand/update-center.py').read_bytes()==z.read(release+'addons/sick-fish-brand/update-center.py')
 # Standalone migration, exact tested binary and original script. Full source/tests in the full ZIP.
 preview_root='Alliance-Sick-Fish-Live-Preview-R1/'
 with zipfile.ZipFile(assets/'Alliance-Sick-Fish-Live-Preview-R1.zip','w',compression=zipfile.ZIP_DEFLATED) as o:
  for n in ('install.sh','README.txt','SHA256SUMS'):
   o.writestr(preview_root+n,(repo/'releases/rc55/preview'/n).read_bytes())
  o.writestr(preview_root+'guppyscreen',z.read(release+'addons/sick-fish-brand/guppyscreen'))
 (assets/'Alliance-Sick-Fish-Live-Preview-R1.zip.sha256').write_text(hashlib.sha256((assets/'Alliance-Sick-Fish-Live-Preview-R1.zip').read_bytes()).hexdigest()+'  Alliance-Sick-Fish-Live-Preview-R1.zip\n')
with zipfile.ZipFile(assets/'Alliance-Barracuda-USB-Installer-Development-R6.zip') as z:
 for n in ('build.py','first-boot.py'):write('usb-installer/'+n,z.read(kit+n))
for p in (repo/'releases/rc55/docs').rglob('*'):
 if p.is_file():write(str(p.relative_to(repo/'releases/rc55/docs')),p.read_bytes())
# Retain unchanged manifest lines exactly; only refresh entries that changed or were added.
m=repo/'SHA256SUMS';seen=set();lines=[]
for line in m.read_text().splitlines():
 h,n=line.split('  ',1);seen.add(n)
 if n in changed:h=hashlib.sha256((repo/n).read_bytes()).hexdigest()
 lines.append(h+'  '+n)
for n in sorted(changed-seen):
 lines.append(hashlib.sha256((repo/n).read_bytes()).hexdigest()+'  '+n)
write('SHA256SUMS',('\n'.join(lines)+'\n').encode())
(out/'source-paths.txt').write_text('\n'.join(sorted(changed))+'\n')
print('PASS: exact approved runtime files and narrowly scoped source/docs:',len(changed),'paths')
