#!/usr/bin/env python3
"""PC-only install transaction tests. No printer calls, no writes to /usr/data.
Uses actual U14/U15/U17 files and a mocked idle check and launch/stop wrapper.
Usage: python3 test_installer.py /path/to/original/U14-or-U15 /path/to/U17
"""
import hashlib, os, pathlib, re, shutil, subprocess, sys, tempfile
P=pathlib.Path(sys.argv[2]).resolve()
U=pathlib.Path(sys.argv[1]).resolve()
BASE=U.name.rsplit("-",1)[-1]
assert BASE in ("U14","U15","U16")
names=("guppyscreen","binary.sha256","update-center.py")
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def test(label, mode, fail_start=False, active=True, mismatch=False):
    with tempfile.TemporaryDirectory(prefix="u17-install-test-") as d:
        t=pathlib.Path(d);b=t/"boot";h=b/"update-center-tool";h.mkdir(parents=True)
        p=t/"package";p.mkdir();m=t/"mock-bin";m.mkdir()
        backup=b/"alliance-barracuda-u17-backup"; marker=t/"running"
        if active:marker.touch()
        for name in names:
            shutil.copy2(U/name,(h if name=="update-center.py" else b)/name)
        if mismatch:(b/"guppyscreen").write_bytes(b"foreign")
        for name in ("guppyscreen","binary.sha256","update-center.py","check-idle.py"):
            shutil.copy2(P/name,p/name)
        script=(P/"install-alliance-u17.sh").read_text()
        # Redirect only paths, and replace hardware-readiness query with fixture.
        script=script.replace("B=/usr/data/GuppyScreen-CFS-C-FB1-Boot","B="+str(b))
        script=script.replace("LOCK=/tmp/alliance-u17-install.lock","LOCK="+str(t/"lock"))
        script=re.sub(r"check_idle\(\)\{.*?\n\}\nworker_idle", "check_idle(){ return 0; }\nworker_idle",script,flags=re.S)
        script=re.sub(r"worker_idle\(\)\{.*?\n\}\nrunning", "worker_idle(){ return 0; }\nrunning",script,flags=re.S)
        script=script.replace('[ "$(id -u)" = 0 ] || fail "Run as root."','true')
        s=p/"install-alliance-u17.sh";s.write_text(script)
        (p/"payload.sha256").write_text("".join(f"{sha(p/n)}  {n}\n" for n in ("guppyscreen","binary.sha256","update-center.py","check-idle.py","install-alliance-u17.sh")))
        (b/"preflight.py").write_text("pass\n")
        (b/"stop-fb1-trial.sh").write_text(f'#!/bin/sh\nrm -f "{marker}"\n')
        failure=f'if [ "$(sha256sum "{b}/guppyscreen" | cut -d" " -f1)" = "{sha(P/"guppyscreen")}" ]; then exit 1; fi\n' if fail_start else ""
        (b/"start-fb1-trial.sh").write_text(f'#!/bin/sh\n{failure}touch "{marker}"\n')
        for n,content in {"pidof":f'[ -f "{marker}" ] && echo 1234',"sleep":"true","sync":"true"}.items():
            f=m/n;f.write_text("#!/bin/sh\n"+content+"\n");f.chmod(0o755)
        env=dict(os.environ,PATH=str(m)+":"+os.environ["PATH"])
        def command(action):return subprocess.run(["sh",str(s),action],env=env,text=True,capture_output=True)
        res=command(mode)
        if mismatch:
            assert res.returncode!=0 and (b/"guppyscreen").read_bytes()==b"foreign" and not backup.exists(),res.stdout+res.stderr
        elif fail_start:
            assert res.returncode!=0 and f"Previous {BASE} display restored." in res.stdout,res.stdout+res.stderr
            assert sha(b/"guppyscreen")==sha(U/"guppyscreen") and sha(h/"update-center.py")==sha(U/"update-center.py") and marker.exists()
        elif mode=="check":
            assert res.returncode==0 and sha(b/"guppyscreen")==sha(U/"guppyscreen"),res.stdout+res.stderr
        else:
            assert res.returncode==0 and sha(b/"guppyscreen")==sha(P/"guppyscreen") and sha(h/"update-center.py")==sha(P/"update-center.py") and marker.exists(),res.stdout+res.stderr
            assert sha(backup/"guppyscreen")==sha(U/"guppyscreen")
            restore=command("restore")
            assert restore.returncode==0 and sha(b/"guppyscreen")==sha(U/"guppyscreen") and sha(h/"update-center.py")==sha(U/"update-center.py") and marker.exists(),restore.stdout+restore.stderr
        print("PASS:",label)
test("read-only check","check")
test(f"running {BASE} installation and restore","install")
test("stopped Guppy installation and restore","install",active=False)
test(f"failed start auto restores verified {BASE}","install",fail_start=True)
test("unexpected baseline rejected before change","install",mismatch=True)
