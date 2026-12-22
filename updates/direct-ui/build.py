#!/usr/bin/env python3
"""Build exact-baseline U19 bootstrap, then U20 in-panel update test."""
import argparse
import hashlib
import importlib.util
import json
import pathlib
import re
import shutil
import struct
import tempfile
import zipfile
from types import SimpleNamespace
from unittest.mock import patch

P = pathlib.Path
ROOT = P(__file__).resolve().parents[2]
OLD_BIN = "51ca30604cd477d25a3504ca440c06826b58b4f6fccdd90c89a6241c4f98a6c1"
OLD_WORKERS = {"U17":"3904b6cf4526d8a50442aff6b4196dabb866b7199760cc4741a8e397f5c3d9a0",
               "U18":"0c712daf9b7a821cfe16651d006597ed26ed945ff29f4d4c92b532c924cd6598"}
LABELS = {
    b"Download update": b"Install update",
    b"Download Alliance update?": b"Install Alliance update?",
    b"Download and checksum-verify the compatible release package. Follow its guide to install; no downloaded scripts run automatically.": b"Download, verify and install the Guppy update? Printer must be idle. Only Guppy restarts; Klipper is untouched.",
}
def digest(data): return hashlib.sha256(data).hexdigest()
def need(ok, msg):
    if not ok: raise RuntimeError(msg)
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod


def label_patch(raw):
    need(digest(raw)==OLD_BIN, "Unexpected preview binary")
    # ELF32 little endian; verify exact NUL-terminated literals are in .rodata.
    need(raw[:6]==b"\x7fELF\x01\x01", "Unexpected ELF")
    shoff=struct.unpack_from("<I",raw,32)[0]
    ent,n,idx=struct.unpack_from("<HHH",raw,46)
    sh=[struct.unpack_from("<10I",raw,shoff+i*ent) for i in range(n)]
    names=raw[sh[idx][4]:sh[idx][4]+sh[idx][5]]
    ro=[x for x in sh if names[x[0]:].split(b"\0",1)[0]==b".rodata"]
    need(len(ro)==1,"Missing rodata")
    lo,sz=ro[0][4:6]
    new=bytearray(raw)
    for a,b in LABELS.items():
        need(len(b)<=len(a) and raw.count(a+b"\0")==1,"Unexpected literal layout")
        pos=raw.index(a+b"\0")
        need(lo<=pos and pos+len(a)+1<=lo+sz,"Literal outside rodata")
        new[pos:pos+len(a)]=b.ljust(len(a),b"\0")
    return bytes(new)


def new_worker(raw,engine):
    """Keep existing worker behavior; replace only Alliance staging with integrated install."""
    s=raw.decode()
    s=s.replace("VERSION='U17'","VERSION='U19'",1)
    s=s.replace("import contextlib\n","import contextlib\nimport subprocess\nfrom types import SimpleNamespace\n",1)
    start=s.index("def madman_stage(expected):")
    end=s.index("def inspect():",start)
    s=s[:start]+'''def madman_stage(expected):
    # Confirmation is on the screen; the GUI worker stays alive independently
    # when the old framebuffer process is deliberately stopped.
    rel=release(REPO);tag=rel['tag_name']
    need(tag==expected and uversion(tag)>uversion(VERSION),'Release changed or not newer')
    m,a=manifest_for(rel);need(m['base_version']==VERSION,'Not a direct compatible update')
    idle()
    target=fetch_asset(a,STORE/m['asset'],lambda msg:report(msg))
    # Check exact baseline and ZIP before telling the display to restart.
    with zipfile.ZipFile(target) as z:
        rows=ui_validate(z,VERSION,tag)
        for n,dst in UI_FILES.items():
            need(sha(regular(dst))==rows[n]['old'],'Unexpected installed baseline '+n)
    report('Verified. Installing Guppy; display will restart.',can_madman=False)
    if os.getsid(0)!=os.getpid():
        os.setsid()
    w=SimpleNamespace(STORE=STORE,VERSION=VERSION,idle=idle,fsync_dir=fsync_dir,
                      atomic_json=atomic_json,json_file=json_file)
    ui_apply(w,target,tag)
    report('Guppy '+tag+' installed successfully.',madman_installed=tag,
           madman_latest=tag,can_madman=False,staged='',busy=False)
''' + s[end:]
    # Reuse the reviewed exact-path transaction engine. Namespace all its
    # globals that could collide with the existing Fluidd update worker.
    p=engine.index("BASE=P(");q=engine.index("def main():")
    part=engine[p:q]
    names=("BASE","FILES","LIMIT","need","sha","regular","validate","replace","status_file","running","stop","start","restore","apply")
    mapping={n: "UI_"+n if n.isupper() else "ui_"+n for n in names}
    # Rename Python tokens only, not file names, strings or attributes.
    import io, tokenize
    tokens=[]
    prev=None
    for tok in tokenize.generate_tokens(io.StringIO(part).readline):
        if tok.type==tokenize.NAME and tok.string in mapping and prev!=".":
            tok=tok._replace(string=mapping[tok.string])
        if tok.type not in (tokenize.NL,tokenize.NEWLINE,tokenize.INDENT,tokenize.DEDENT):
            prev=tok.string
        tokens.append(tok)
    part=tokenize.untokenize(tokens)
    # P alias used in original engine.
    part="P=Path\n"+part
    pos=s.index("if __name__=='__main__':")
    s=s[:pos]+"\n# Exact GUI-only transaction engine (from RC5.1 runtime/auto-update.py)\n"+part+"\n"+s[pos:]
    return s.encode()


def bootstrap(engine):
    # Existing RC5.1 transaction validator + exact one-time release selection.
    s=engine[:engine.index("def main():")]
    return (s+'''
def main():
    need(os.geteuid()==0,'Run as root via SSH once')
    accepted={'U17':'3904b6cf4526d8a50442aff6b4196dabb866b7199760cc4741a8e397f5c3d9a0',
              'U18':'0c712daf9b7a821cfe16651d006597ed26ed945ff29f4d4c92b532c924cd6598'}
    h=sha(regular(FILES['update-center.py']))
    version=next((v for v,x in accepted.items() if x==h),None)
    need(version is not None,'Unexpected helper baseline; no files changed')
    need(sha(regular(FILES['guppyscreen']))=='51ca30604cd477d25a3504ca440c06826b58b4f6fccdd90c89a6241c4f98a6c1','Not owner English preview U17/U18')
    w=SourceFileLoader('alliance_bootstrap',str(FILES['update-center.py'])).load_module()
    need(w.VERSION==version,'Unexpected helper version')
    w.secure_dir(w.RUN);w.secure_dir(w.STORE)
    with (w.RUN/'worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        w.idle()
        rel=w.release(w.REPO,'U19-bootstrap')
        name='U19-from-'+version+'.zip'
        target=w.fetch_asset(w.asset(rel,name),w.STORE/name,print)
        apply(w,target,'U19')
        print('PASS: U19 direct screen installation enabled. Open Update Center and check for U20.')
if __name__=='__main__':
    try:main()
    except Exception as exc:sys.exit('STOP: '+str(exc))
''').encode()


def build(out):
    make=load("make_ui_update",ROOT/"tools/make-ui-update.py")
    engine_path=ROOT/"runtime/auto-update.py"; engine=engine_path.read_text()
    need(digest(engine_path.read_bytes())=="dc222b295f339f3a87207ba08bb0fc2b666563a045d7bcf2fed36636a5c1ea8a","Unexpected engine")
    auto=load("auto_update",engine_path)
    raw=(ROOT/"payload/guppy/update-center-tool/update-center.py").read_bytes()
    need(digest(raw)==OLD_WORKERS["U17"],"Unexpected helper")
    binraw=(ROOT/"addons/print-preview/guppyscreen-english").read_bytes()
    newbin=label_patch(binraw)
    w19=new_worker(raw,engine)
    w18=raw.replace(b"VERSION='U17'\n",b"VERSION='U18'\n",1)
    need(digest(w18)==OLD_WORKERS["U18"],"U18 helper mismatch")
    w20=w19.replace(b"VERSION='U19'\n",b"VERSION='U20'\n",1)
    compile(w19,"U19-helper","exec");compile(w20,"U20-helper","exec")
    out.mkdir(parents=True,exist_ok=True)
    (out/"install-u19.py").write_bytes(bootstrap(engine))
    compile((out/"install-u19.py").read_bytes(),"bootstrap","exec")
    with tempfile.TemporaryDirectory() as tmp:
        work=P(tmp)
        for v,b,w in (("U17",binraw,raw),("U18",binraw,w18),("U19",newbin,w19),("U20",newbin,w20)):
            d=work/v;d.mkdir()
            (d/"guppyscreen").write_bytes(b);(d/"guppyscreen").chmod(0o755)
            (d/"binary.sha256").write_text(digest(b)+"  guppyscreen\n")
            (d/"update-center.py").write_bytes(w)
        for base in ("U17","U18"):
            asset=make.make(work/base,work/"U19",base,"U19",work/("from-"+base))
            shutil.copyfile(asset,out/("U19-from-"+base+".zip"))
            with zipfile.ZipFile(asset) as z:auto.validate(z,base,"U19")
            # Exercise exact bootstrap replacement and restore with mocked GUI.
            store=work/("store-"+base);store.mkdir()
            paths={n:work/base/n for n in make.NAMES}
            worker=SimpleNamespace(STORE=store,VERSION=base,idle=lambda:None,
                                   fsync_dir=lambda p:None,
                                   atomic_json=lambda p,v:p.write_text(json.dumps(v)),
                                   json_file=lambda p:json.loads(p.read_text()))
            before={n:make.sha(p) for n,p in paths.items()}
            with patch.multiple(auto,FILES=paths,stop=lambda w:None,start=lambda w:None):
                auto.apply(worker,asset,"U19")
                need(all(make.sha(paths[n])==make.sha(work/"U19"/n) for n in make.NAMES),"Bootstrap verification")
                auto.restore(worker)
                need(all(make.sha(p)==before[n] for n,p in paths.items()),"Bootstrap rollback")
        asset=make.make(work/"U19",work/"U20","U19","U20",out)
        helper=load("direct_ui_u19",work/"U19"/"update-center.py")
        store=work/"store-direct";store.mkdir()
        paths={n:work/"U19"/n for n in make.NAMES}
        before={n:make.sha(p) for n,p in paths.items()}
        messages=[]
        with patch.multiple(helper,STORE=store,UI_FILES=paths,
            idle=lambda:None,release=lambda repo:{"tag_name":"U20"},
            manifest_for=lambda rel:({"base_version":"U19","asset":asset.name},None),
            fetch_asset=lambda *a:asset,report=lambda msg=None,**kw:messages.append((msg,kw)),
            ui_stop=lambda w:None,ui_start=lambda w:None),patch.object(helper.os,"setsid",lambda:None):
            helper.madman_stage("U20")
            need(all(make.sha(paths[n])==make.sha(work/"U20"/n) for n in make.NAMES),"Direct UI install")
            need(messages[-1][1].get("madman_installed")=="U20","Missing direct success status")
            worker=SimpleNamespace(STORE=store,VERSION="U19",idle=lambda:None,
                fsync_dir=helper.fsync_dir,atomic_json=helper.atomic_json,json_file=helper.json_file)
            helper.ui_restore(worker)
            need(all(make.sha(paths[n])==before[n] for n in paths),"Direct UI rollback")
        print("PASS: U17/U18 exact bootstrap transactions, U19 direct U20 action, rollback; mocked display only")
    for p in sorted(out.iterdir()): print(digest(p.read_bytes()),p.name)
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--out",required=True,type=P)
    build(a.parse_args().out)
