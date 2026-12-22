#!/usr/bin/env python3
"""K1 Max CFS-C permanent hook preparation. Does not write block devices."""
import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CAPACITY = 314572800
HOOK = Path("apps/etc/init.d/S51user")
MARK = b"# BEGIN K1MAX PERSISTENT STARTUP HOOK"
INSERT = b"""# BEGIN K1MAX PERSISTENT STARTUP HOOK
# Apply persistent bind mounts before native Klipper starts.
_k1max_native_status=$?
if [ "$_k1max_native_status" -eq 0 ] && [ "${1:-}" = start ] && [ -x /usr/data/patch.sh ]; then
    sh /usr/data/patch.sh || echo "K1 Max persistent patch failed" >&2
fi
# Preserve the status consumed by the original final exit $? line.
(exit "$_k1max_native_status")
# END K1MAX PERSISTENT STARTUP HOOK

"""
HOST_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]{0,251}$")
HASH = re.compile(r"^[a-f0-9]{64}$")

def require(ok, message):
    if not ok:
        raise RuntimeError(message)
def run(args, **kwargs):
    print("+", shlex.join([str(x) for x in args]), file=sys.stderr, flush=True)
    return subprocess.run([str(x) for x in args], check=True, **kwargs)
def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()
def atomic_json(path, obj):
    with open(path, "x") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")
def ssh(host, port, cmd, **kw):
    require(HOST_PATTERN.fullmatch(host) is not None, "Use a printer IPv4 address or DNS name.")
    # No password storage, host-key bypass, TTY data conversion, or auto trust.
    return run(["ssh", "-T", "-p", str(port), "-o", "ConnectTimeout=10",
                "-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=6",
                "root@" + host, cmd], **kw)

PROBE = r'''
set -eu
[ "$(id -u)" = 0 ] || exit 5
printf 'MODEL='; /usr/apps/usr/bin/x2000_get_sn_mac.sh model
printf 'SLOT='; dd if=/dev/mmcblk0p1 bs=1 count=32 2>/dev/null | tr '\000\r\n' ' ' ; echo
printf 'MOUNT='; awk '$2=="/usr/deplibs" {print $1, $3, $4}' /proc/mounts
printf 'P7='; awk '$4=="mmcblk0p7" {print $3}' /proc/partitions
printf 'P8='; awk '$4=="mmcblk0p8" {print $3}' /proc/partitions
printf 'ID='; hostname
printf 'SEED='; sha256sum /bin/seed.sh
printf 'HOOK='; sha256sum /usr/deplibs/apps/etc/init.d/S51user
printf 'HOOK_EXIST='; if grep -q '/usr/data/patch.sh' /usr/deplibs/apps/etc/init.d/S51user; then echo yes; else echo no; fi
printf 'PATCH='; if [ -x /usr/data/patch.sh ] && sh -n /usr/data/patch.sh; then echo ready; else echo absent_or_invalid; fi
'''
def parse_probe(raw):
    info = {}
    for line in raw.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            require(k not in info, "Duplicate probe field: " + k)
            info[k] = v.strip()
    require(info.get("MODEL") in ("CR-K1 Max", "GS-01"), "Unexpected printer model: " + str(info.get("MODEL")))
    bits = info.get("MOUNT", "").split()
    require(len(bits) == 3 and bits[0] in ("/dev/mmcblk0p7", "/dev/mmcblk0p8")
            and bits[1] == "squashfs" and "ro" in bits[2].split(","), "Unexpected /usr/deplibs mount")
    dev = bits[0]
    # Only accept the observed mapping; disagreement is a hard stop.
    require(info.get("SLOT") == ("ota:kernel" if dev.endswith("7") else "ota:kernel2"),
            "Boot flag and mounted partition disagree")
    cap = int(info.get("P" + dev[-1], "0")) * 1024
    require(cap == CAPACITY, "Different partition size: this release only supports verified 300 MiB layout")
    require(bool(info.get("ID")), "Missing printer hostname")
    require(all(HASH.fullmatch(info.get(k, "").split()[0] if info.get(k) else "") for k in ("SEED","HOOK")),
            "Missing or malformed boot script checksums")
    require(info.get("HOOK_EXIST") in ("yes","no"), "Missing hook status")
    require(info.get("PATCH") in ("ready","absent_or_invalid"), "Missing patch status")
    return {"model": info["MODEL"], "hostname":info["ID"],"slot": info["SLOT"],
            "device":dev,"capacity":cap,"seed_sha256":info["SEED"].split()[0],
            "hook_sha256":info["HOOK"].split()[0],"hook_exists":info["HOOK_EXIST"]=="yes",
            "patch_ready":info["PATCH"]=="ready"}

def probe(host, port):
    raw = ssh(host, port, PROBE, stdout=subprocess.PIPE, text=True).stdout
    result = parse_probe(raw)
    print(json.dumps(result, indent=2), flush=True)
    return result

def remote_sha(host, port, path):
    raw = ssh(host, port, "sha256sum " + shlex.quote(path), stdout=subprocess.PIPE, text=True).stdout
    val = raw.split()[0] if raw.split() else ""
    require(HASH.fullmatch(val) is not None, "Remote SHA-256 unavailable")
    return val

def patch_bytes(original):
    require(b"\r" not in original, "Unexpected DOS line endings in native boot script")
    require(original.startswith(b"#!/bin/sh\n"), "Unsupported S51user interpreter")
    require(b"/usr/data/patch.sh" not in original and MARK not in original,
            "Hook already exists or custom hook detected; do not insert a duplicate")
    require(re.search(rb"(?m)^\s*start\)\s*$", original) is not None and
            re.search(rb"(?m)^\s*esac\s*$", original) is not None,
            "Native S51user service layout not recognized")
    matches = list(re.finditer(rb"(?m)^exit \$\?\s*$", original))
    require(len(matches) == 1 and not original[matches[0].end():].strip(),
            "Expected exactly one final exit $? line")
    where = matches[0].start()
    return original[:where] + INSERT + original[where:]

def superblock(path):
    out = run(["unsquashfs","-s",path], stdout=subprocess.PIPE, text=True).stdout
    print(out)
    require("SQUASHFS 4:0" in out, "Not a supported SquashFS v4 image")
    require(re.search(r"(?m)^Compression lzo\s*$",out) is not None, "Unsupported compression")
    require(re.search(r"(?m)^Block size 131072\s*$",out) is not None, "Unsupported block size")
    required = ["Filesystem is exportable via NFS","Inodes are compressed","Data is compressed",
                "Uids/Gids (Id table) are compressed","Fragments are compressed",
                "Tailends are not packed into fragments","Xattrs are compressed","Duplicates are removed"]
    require(all(x in out for x in required), "Superblock settings differ from verified source image")
    return out

def inventory(root, skip=HOOK):
    result = {}
    hardlinks = {}
    for folder, dirs, files in os.walk(root, followlinks=False):
        for item in sorted(dirs + files):
            p = Path(folder)/item
            rel = p.relative_to(root)
            s = p.lstat()
            kind = stat.S_IFMT(s.st_mode)
            attrs = {k:os.getxattr(p,k,follow_symlinks=False).hex() for k in sorted(os.listxattr(p,follow_symlinks=False))}
            record=[s.st_mode,s.st_uid,s.st_gid,int(s.st_mtime),attrs]
            if kind == stat.S_IFREG:
                record += [sha(p) if rel != skip else "<hook>"]
                if s.st_nlink > 1:
                    hardlinks.setdefault((s.st_dev,s.st_ino), []).append(str(rel))
            elif kind == stat.S_IFLNK:
                record += [os.readlink(p)]
            elif kind in (stat.S_IFCHR,stat.S_IFBLK):
                record += [s.st_rdev]
            elif kind not in (stat.S_IFDIR,stat.S_IFIFO,stat.S_IFSOCK):
                raise RuntimeError("Unknown file type: "+str(rel))
            result[str(rel)]=record
    return result, sorted(sorted(v) for v in hardlinks.values())

def build_root(original, output, expected_hook=None):
    """Only image-building subprocess runs with sudo; no block device operations."""
    require(os.geteuid()==0, "Image extraction requires sudo to preserve owners")
    require(original.is_file() and original.stat().st_size==CAPACITY, "Supply the full 300 MiB original partition image")
    require(not output.exists(), "Output image already exists")
    before=superblock(original)
    working=Path(tempfile.mkdtemp(prefix="k1max-squashfs-",dir=original.parent))
    try:
        old, check = working/"original",working/"verification"
        run(["unsquashfs","-d",old,original])
        p=old/HOOK
        require(p.is_file() and not p.is_symlink(), "S51user must be a regular file")
        st=p.stat()
        require(st.st_uid==0 and st.st_nlink==1 and st.st_mode&0o111, "Unexpected S51user metadata")
        previous=p.read_bytes()
        if expected_hook is not None:
            require(hashlib.sha256(previous).hexdigest()==expected_hook, "Boot script differs from live partition snapshot")
        patched=patch_bytes(previous)
        original_tree=inventory(old)
        p.write_bytes(patched)
        os.utime(p,ns=(st.st_atime_ns,st.st_mtime_ns))
        run(["sh","-n",p])
        run(["mksquashfs",old,output,"-comp","lzo","-b","131072","-noappend","-processors","2"])
        require(output.stat().st_size<=CAPACITY,"Repacked image too large")
        after=superblock(output)
        run(["unsquashfs","-d",check,output])
        require((check/HOOK).read_bytes()==patched, "Repacked hook differs from intended content")
        require(inventory(check)==original_tree,"Unexpected file content, ownership, permission, xattr, link or timestamp change")
        run(["sh","-n",check/HOOK])
        # Evidence must include the hook from the repacked image, not just edited source.
        print("VERIFIED: only S51user content changed, metadata and every other entry match.")
        print("Original hook SHA-256:",hashlib.sha256(previous).hexdigest())
        print("New hook SHA-256:",hashlib.sha256(patched).hexdigest())
        print(patched.decode("utf-8"))
        # Permit unprivileged transfer by the original WSL user.
        os.chmod(output,0o644)
        if os.environ.get("SUDO_UID"):
            os.chown(output,int(os.environ["SUDO_UID"]),int(os.environ["SUDO_GID"]))
    finally:
        shutil.rmtree(working)

def workspace():
    root=Path.home()/"K1Max-Boot-Hook-Backups"
    root.mkdir(mode=0o700,exist_ok=True)
    d=Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S-"),dir=root))
    print("Backup workspace:",d,flush=True)
    return d

def finish_build(d, info, original):
    new = d/"deplibs-modified.img"
    command=["sudo",sys.executable,Path(__file__).resolve(),"_build",original,new]
    if info.get("hook_sha256"): command += ["--hook-sha256",info["hook_sha256"]]
    run(command)
    require(new.stat().st_size <= info["capacity"], "Image too large")
    info.update(original_sha256=sha(original), modified_sha256=sha(new),
                modified_bytes=new.stat().st_size, original_bytes=original.stat().st_size)
    atomic_json(d/"manifest.json",info)
    print("\nVERIFIED IMAGE PREPARED. No printer partition written.")
    print("Original backup:",original)
    print("Modified image:",new)
    print("Manifest:",d/"manifest.json")
    if shutil.which("wslpath"):
        print("Windows-visible backup location:",run(["wslpath","-w",d],stdout=subprocess.PIPE,text=True).stdout.strip())
    return d

def prepare(host, port):
    info=probe(host,port)
    require(not info["hook_exists"], "This printer already has a persistent hook; no modification needed")
    free=shutil.disk_usage(Path.home()).free
    require(free>=2*1024**3,"Need at least 2 GiB free in WSL Linux filesystem")
    d=workspace(); orig=d/"deplibs-original.img"
    print("Reading full partition",info["device"],"- this can take a while.",flush=True)
    with open(orig,"xb") as f:
        ssh(host,port,"dd if="+info["device"]+" bs=1M",stdout=f)
        f.flush(); os.fsync(f.fileno())
    require(orig.stat().st_size==info["capacity"],"Partition transfer incomplete")
    before=remote_sha(host,port,info["device"])
    require(sha(orig)==before,"Full partition SHA-256 mismatch; do not use this backup")
    require(probe(host,port)==info,"Printer changed during backup")
    info.update(host=host,port=port,source="live")
    return finish_build(d,info,orig)

def local(image):
    source=image.resolve()
    require(source.is_file() and source.stat().st_size==CAPACITY,"Choose the original full 300 MiB image")
    require(shutil.disk_usage(Path.home()).free>=2*1024**3,"Need 2 GiB free in WSL")
    d=workspace(); orig=d/"deplibs-original.img"
    shutil.copyfile(source,orig)
    require(sha(source)==sha(orig),"Local backup copy SHA mismatch")
    info={"source":"local-image","capacity":CAPACITY,"device":None,"hostname":None}
    return finish_build(d,info,orig)

def load_manifest(d):
    m=json.loads((d/"manifest.json").read_text())
    for k in ("original_sha256","modified_sha256"):
        require(HASH.fullmatch(m[k]) is not None,"Bad manifest checksum")
    for filename,key in (("deplibs-original.img","original_sha256"),("deplibs-modified.img","modified_sha256")):
        require(sha(d/filename)==m[key],"Local image checksum mismatch: "+filename)
    require((d/"deplibs-original.img").stat().st_size==CAPACITY,"Original backup size changed")
    require((d/"deplibs-modified.img").stat().st_size==m["modified_bytes"]<=CAPACITY,"Modified image size changed")
    return m

def stage(host,port,d):
    m=load_manifest(d)
    info=probe(host,port)
    require(not info["hook_exists"],"Hook is already present")
    require(info["patch_ready"],"Install and verify /usr/data/patch.sh first; staging refused")
    require(m["source"]=="live","Local-image builds cannot be staged without live-printer provenance")
    for k in ("model","hostname","slot","device","capacity","seed_sha256","hook_sha256"):
        require(m[k]==info[k],"Printer identity or boot layout changed: "+k)
    require(remote_sha(host,port,info["device"])==m["original_sha256"],"Active partition differs from verified backup")
    # Upload ONLY a new ordinary file to persistent storage, deliberately not to /dev.
    target="/usr/data/k1max-deplibs-"+m["modified_sha256"][:16]+".img"
    cmd="set -eu; umask 077; set -C; cat > "+shlex.quote(target)
    with open(d/"deplibs-modified.img","rb") as f:
        ssh(host,port,cmd,stdin=f)
    require(remote_sha(host,port,target)==m["modified_sha256"],"Staged image did not verify")
    print("\nSTAGED AND VERIFIED:",target)
    print("Target partition:",info["device"])
    print("Backup SHA256:",m["original_sha256"])
    print("New image SHA256:",m["modified_sha256"])
    print("STOP: no partition write or reboot was performed.")
    print("Use a separately reviewed offline/recovery flash procedure. Do not overwrite a mounted filesystem automatically.")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    sub=ap.add_subparsers(dest="mode",required=True)
    for n in ("probe","prepare","stage"):
        p=sub.add_parser(n); p.add_argument("host");p.add_argument("--port",type=int,default=22)
        if n=="stage":p.add_argument("workspace",type=Path)
    p=sub.add_parser("local");p.add_argument("image",type=Path)
    p=sub.add_parser("_build");p.add_argument("original",type=Path);p.add_argument("output",type=Path);p.add_argument("--hook-sha256")
    a=ap.parse_args()
    if hasattr(a,"port"):require(1<=a.port<=65535,"Bad port")
    if a.mode in ("prepare","local","_build"):
        for tool in ("unsquashfs","mksquashfs"):
            require(shutil.which(tool),"Install squashfs-tools in Ubuntu: sudo apt install squashfs-tools")
    if a.mode=="probe":probe(a.host,a.port)
    elif a.mode=="prepare":prepare(a.host,a.port)
    elif a.mode=="local":local(a.image)
    elif a.mode=="stage":stage(a.host,a.port,a.workspace.resolve())
    else:build_root(a.original.resolve(),a.output.resolve(),a.hook_sha256)

if __name__=="__main__":
    try:main()
    except (RuntimeError,OSError,subprocess.CalledProcessError,ValueError,KeyError) as e:
        print("STOP:",e,file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nCancelled. Keep any backup files for inspection.",file=sys.stderr);sys.exit(130)
