#!/usr/bin/env python3
"""Create an exact U-number update from reviewed old/new UI payload directories."""
import argparse,hashlib,json,pathlib,re,zipfile
P=pathlib.Path
NAMES=('guppyscreen','binary.sha256','update-center.py')
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(65536),b''):h.update(b)
    return h.hexdigest()
def make(old,new,base,tag,out):
    if not all(re.fullmatch(r'U[1-9]\d{0,3}',t) for t in (base,tag)) or int(tag[1:])<=int(base[1:]):raise ValueError('Invalid version transition')
    for root in (old,new):
        if not all((root/n).is_file() for n in NAMES):raise ValueError('Missing UI payload')
        if (root/'binary.sha256').read_text().strip()!=sha(root/'guppyscreen')+'  guppyscreen':raise ValueError('Bad GUI checksum')
    if not re.search(r"(?m)^VERSION=['\"]"+tag+r"['\"]", (new/'update-center.py').read_text()):raise ValueError('Updater must declare target version')
    if not re.search(r"(?m)^VERSION=['\"]"+base+r"['\"]", (old/'update-center.py').read_text()):raise ValueError('Updater must declare base version')
    out.mkdir(parents=True,exist_ok=True)
    asset=out/('K1Max-Guppy-Barracuda-'+tag+'.zip')
    plan={'schema':1,'base_version':base,'release':tag,'files':{n:{'old':sha(old/n),'new':sha(new/n)} for n in NAMES}}
    with zipfile.ZipFile(asset,'x',zipfile.ZIP_DEFLATED) as z:
        for n in NAMES:z.write(new/n,n)
        z.writestr('update-plan.json',json.dumps(plan,sort_keys=True,indent=2))
    manifest={'schema':1,'product':'K1Max-CFS-C-Madman','kind':'incremental','base_version':base,'release':tag,'asset':asset.name,'sha256':sha(asset)}
    with (out/'madman-update.json').open('x') as f:json.dump(manifest,f,indent=2);f.write('\n')
    return asset
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for x in ('old','new','out'):p.add_argument('--'+x,type=P,required=True)
    p.add_argument('--base',required=True);p.add_argument('--tag',required=True)
    a=p.parse_args();print(make(a.old,a.new,a.base,a.tag,a.out))
