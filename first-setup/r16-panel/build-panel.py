#!/usr/bin/env python3
"""Build R15/U28 -> U29 bridge and U29 -> R16/U30 in-place package.
Inputs are exact previously published R15 and R16 manual ZIP assets.
The existing U28 engine supports only three exact files, so the bridge is
the only UI-only change. U30 uses exact R16 assets, with the new worker.
"""
import ast, hashlib, json, pathlib, sys, zipfile
P=pathlib.Path
HERE=P(__file__).resolve().parent
ROOT='Alliance-K1Max-CFSC-Release-RC5/'
REFS={
    'guppyscreen':'addons/sick-fish-brand/guppyscreen',
    'update-center.py':'addons/sick-fish-brand/update-center.py',
    'cfsc_calibration.py':'payload/backend/cfsc_calibration.py',
    '70_wipe_purge.cfg':'optional/K1Max-Macro-Pack-v1/config/70_wipe_purge.cfg',
    'setup-wizard.py':'payload/guppy/setup-wizard.py',
}
EXPECTED={
    'guppyscreen':('a889cfbc60818d48e88597d2a3900e92a3dbd950072c598c11d5073de4058b52','3e27ec0e6f6987f69660646e1ad5a55f50b4b5008393dc1ee2980f65044cb638'),
    'update-center.py':('cd9e560c5e8f959af61160375af474654e244e3f1e49dd91b8ac6e91fbf7951f',)*2,
    'cfsc_calibration.py':('20df7e44d6fbbef7f994c41ff1907625f4cfa01e59be98f105105f1ab57a40cc','5a3d62512b50e57ec2184a0c335fd6ab24b3fe68f555c8d4bf600cc0abdcac3f'),
    '70_wipe_purge.cfg':('539249b98324566f3ca7c43eadc2e21befe49e7d74018d004869fb514007a514','75f031b2c940f3eeef94a1732ed742b97ad2b3c1e3f3f0cfdfa0512725a6e581'),
}
ORIG=b'Download, verify and install the Barracuda update? Printer must be idle. Only the screen restarts; Klipper is untouched.'
CONFIRM=b'Install R16? Printer idle, unloaded, heaters off and cool. This installs software and restarts Klipper and the screen.'
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def once(s,a,b):
    need(s.count(a)==1,'Unexpected anchor: '+repr(a[:80]))
    return s.replace(a,b,1)
def read(root):
    if root.is_dir():return {n:(root/f).read_bytes() for n,f in REFS.items()}
    with zipfile.ZipFile(root) as z:
        return {n:z.read(ROOT+f) for n,f in REFS.items()}
def checksum(raw):return (sha(raw)+'  guppyscreen\n').encode()
def bridge_screen(b):
    need(len(CONFIRM)<=len(ORIG),'Confirmation must fit exact existing string')
    replacement=CONFIRM+b'\x00'*(len(ORIG)-len(CONFIRM))
    new=once(b,ORIG+b'\x00',replacement+b'\x00')
    need(len(new)==len(b),'ELF length changed')
    need(new[:b.index(ORIG)]==b[:b.index(ORIG)] and
         new[b.index(ORIG)+len(ORIG):]==b[b.index(ORIG)+len(ORIG):],
         'Unexpected ELF change')
    return new
def worker(raw,version,static,final_hash):
    s=raw.decode()
    s=once(s,"VERSION='U28'","VERSION="+repr(version))
    # Existing update actions and UI transaction engine retained.
    s=once(s,"def alliance_check():\n","def alliance_check():\n    if VERSION=='U29':return r16_check()\n")
    s=once(s,"def madman_stage(expected):\n","def madman_stage(expected):\n    if VERSION=='U29':return r16_stage(expected)\n")
    s=once(s,"elif action=='madman':madman_stage(expected)","elif action=='madman':madman_stage(expected)\n            elif action=='recover-r16':r16_restore()")
    s=once(s,"if action=='madman':ui_drop_inherited_fds()","if action in ('madman','recover-r16'):ui_drop_inherited_fds()")
    s=once(s,"if action=='madman':ui_redirect_log()","if action in ('madman','recover-r16'):ui_redirect_log()")
    s=once(s,"madman_installed=VERSION,","madman_installed='U30 / R16' if VERSION=='U30' else VERSION,")
    s=once(s,"report('Ready. Check for updates.')","report('Interrupted R16 update — recovery required.' if r16_pending() else 'Ready. Check for updates.')")
    s=once(s,"def check_all():\n","def check_all():\n    need(not r16_pending(),'Interrupted R16 update — recovery required')\n")
    s=once(s,"def run(action,expected=''):\n","def run(action,expected=''):\n")
    s=once(s,"            if action=='inspect':","            need(action in ('inspect','recover-r16') or not r16_pending(),'Interrupted R16 update — recovery required')\n            if action=='inspect':")
    s=once(s," | UI '+new+' ready'"," | '+new+' ready'")
    s=once(s,"moonraker|madman TAG","moonraker|madman TAG|recover-r16")
    # Pending journal is evaluated under the existing private worker lock.
    code=(HERE/'migration.py').read_text().replace('@STATIC@',repr(static)).replace('@WORKER_NEW@',repr(final_hash))
    code+="\n\ndef r16_pending():\n    return r16_journal().exists() and json_file(r16_journal()).get('state') not in ('installed','restored')\n"
    s=once(s,"if __name__=='__main__':\n",code+"\nif __name__=='__main__':\n")
    ast.parse(s,feature_version=(3,8));compile(s,'update-center.py','exec')
    return s.encode()
def archive(path,files):
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for n,b in sorted(files.items()):
            info=zipfile.ZipInfo(n,date_time=(2026,12,25,0,0,0))
            info.external_attr=0o100644<<16
            z.writestr(info,b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
def build(oldpath,newpath,out):
    old,new=read(oldpath),read(newpath)
    for n,pair in EXPECTED.items():need((sha(old[n]),sha(new[n]))==pair,'Unreviewed '+n)
    need(old['setup-wizard.py']!=new['setup-wizard.py'],'Missing R16 setup helper')
    need(new['setup-wizard.py'].count(b"if old == 35:")==1 and new['setup-wizard.py'].count(b"b'35' + raw[m.end(2):]")==1,'Unexpected R16 setup helper')
    bridge={'guppyscreen':bridge_screen(old['guppyscreen'])}
    old['binary.sha256']=checksum(old['guppyscreen'])
    new['binary.sha256']=checksum(new['guppyscreen'])
    bridge['binary.sha256']=checksum(bridge['guppyscreen'])
    static={n:{'old':sha(bridge.get(n,old[n])),'new':sha(new[n])} for n in old if n!='update-center.py'}
    final_worker=worker(old['update-center.py'],'U30',static,'')
    bridge['update-center.py']=worker(old['update-center.py'],'U29',static,sha(final_worker))
    new['update-center.py']=final_worker
    plan29={'schema':1,'base_version':'U28','release':'U29','files':{
        n:{'old':sha(old[n]),'new':sha(b)} for n,b in bridge.items()}}
    plan30={'schema':1,'product':'K1Max-CFS-C-Madman','release':'R16','base_version':'U29',
            'files':dict(static,**{'update-center.py':{'old':sha(bridge['update-center.py']),'new':sha(final_worker)}})}
    for tag,base,files,planname,plan in (
        ('U29','U28',bridge,'update-plan.json',plan29),
        ('U30','U29',new,'r16-plan.json',plan30)):
        d=out/tag;d.mkdir(parents=True,exist_ok=True)
        name='K1Max-Guppy-Barracuda-'+tag+'.zip';pkg=d/name
        archive(pkg,dict(files,**{planname:json.dumps(plan,sort_keys=True).encode()}))
        m={'schema':1,'product':'K1Max-CFS-C-Madman','release':tag,'kind':'incremental',
           'base_version':base,'asset':name,'sha256':sha(pkg.read_bytes())}
        (d/'madman-update.json').write_text(json.dumps(m,sort_keys=True,indent=2)+'\n')
    print('PASS: exact R15 and R16 artifacts, U29 UI-only bridge, U30 R16 payload + worker')
if __name__=='__main__':build(*map(P,sys.argv[1:]))
