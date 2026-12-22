"""Stage the exact owner-verified U23 into an already-staged U22 fresh installation."""
import hashlib,json,os,shutil,stat
from pathlib import Path
import zipfile
from importlib.machinery import SourceFileLoader
ROOT=Path(__file__).resolve().parent
def stage(guppy):
    guppy=Path(guppy)
    i=SourceFileLoader('backup_u23_package',str(ROOT/'install.py')).load_module()
    rows=i.check_package()
    paths={'guppyscreen':guppy/'guppyscreen','binary.sha256':guppy/'binary.sha256','update-center.py':guppy/'update-center-tool/update-center.py'}
    for n,p in paths.items():i.need(i.sha(i.regular(p))==rows[n]['old'],'U22 fresh stage hash mismatch '+n)
    w=SourceFileLoader('u22_validation',str(paths['update-center.py'])).load_module()
    helper=guppy/'backup-tool'
    i.need(not helper.exists() and not helper.is_symlink(),'Unexpected backup helper directory')
    with zipfile.ZipFile(ROOT/'ui-update.zip') as z:
        i.need(w.ui_validate(z,'U22','U23')==rows,'Invalid U23 update package')
        helper.mkdir(mode=0o700)
        for n in sorted(i.NAMES):
            with (helper/n).open('xb') as out,(ROOT/'backup-tool'/n).open('rb') as src:shutil.copyfileobj(src,out,65536)
            (helper/n).chmod(0o600)
        for n,p in paths.items():
            with p.open('wb') as out,z.open(n) as src:shutil.copyfileobj(src,out,65536)
            p.chmod(0o755 if n=='guppyscreen' else 0o644)
            i.need(i.sha(p)==rows[n]['new'],'U23 staged checksum mismatch '+n)
    print('PASS: exact U23 backup panel and helpers staged.')
