import hashlib,json,pathlib,subprocess,sys,zipfile
root=pathlib.Path(__file__).resolve().parent
out=pathlib.Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
plan=json.loads((root/'update-plan.json').read_text())
with zipfile.ZipFile(sys.argv[2]) as z:
    entries=[n for n in z.namelist() if n.split('/')[-1]=='guppyscreen']
    assert len(entries)==1,entries
    baseline=z.read(entries[0])
assert sha(baseline)==plan['files']['guppyscreen']['old']
(out/'baseline').write_bytes(baseline)
delta=b''.join(p.read_bytes() for p in sorted(root.glob('delta-*')))
assert sha(delta)=='a0e6ab5c3c91f87a66bbaa6d8df7e2605e13088c9226681cbd6c298d84584cba'
(out/'delta.zst').write_bytes(delta)
subprocess.run(['zstd','-q','-d','--patch-from='+str(out/'baseline'),str(out/'delta.zst'),'-o',str(out/'guppyscreen'),'-f'],check=True)
files={n:(out/n).read_bytes() if n=='guppyscreen' else (root/n).read_bytes() for n in plan['files']}
for n,b in files.items():assert sha(b)==plan['files'][n]['new'],n
assert files['binary.sha256'].decode().strip()==sha(files['guppyscreen'])+'  guppyscreen'
assert b"VERSION='U27'" in files['update-center.py']
files['update-plan.json']=(root/'update-plan.json').read_bytes()
asset=out/'K1Max-Guppy-Barracuda-U27.zip'
with zipfile.ZipFile(asset,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for n,b in files.items():
        zi=zipfile.ZipInfo(n,date_time=(2026,12,24,0,0,0))
        zi.create_system=3;zi.external_attr=(0o100755 if n=='guppyscreen' else 0o100644)<<16
        z.writestr(zi,b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
manifest={'schema':1,'product':'K1Max-CFS-C-Madman','kind':'incremental','base_version':'U26','release':'U27','asset':asset.name,'sha256':sha(asset.read_bytes())}
(out/'madman-update.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('PASS: exact U27 binary and package members verified:',manifest)
