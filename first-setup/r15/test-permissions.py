#!/usr/bin/env python3
"""Root-only isolated filesystem checks, never touches printer paths."""
import os,pathlib,runpy,stat,sys,tempfile,types
from unittest.mock import patch
P=pathlib.Path
f=runpy.run_path(str(P(__file__).with_name('update-permissions.py')))
raw=P(sys.argv[1]).read_bytes()
scope={'__file__':sys.argv[1],'__name__':'permission_test'}
exec(compile(f['patch_worker'](raw),'worker','exec'),scope)
repair=scope['secure_update_store']
assert os.geteuid()==0
with tempfile.TemporaryDirectory() as t:
    root=P(t);store=root/'update-center';store.mkdir(mode=0o755)
    child=store/'untouched';child.write_text('original');os.chown(child,12345,12345)
    os.chown(store,12345,12345)
    with patch('pwd.getpwnam',return_value=types.SimpleNamespace(pw_uid=12345)):
        repair(store)
        st=store.stat();assert (st.st_uid,st.st_gid,stat.S_IMODE(st.st_mode))==(0,0,0o700)
        assert child.read_text()=='original' and child.stat().st_uid==12345
        repair(store)
        fresh=root/'fresh';repair(fresh);assert stat.S_IMODE(fresh.stat().st_mode)==0o700
        other=root/'unexpected';other.mkdir(mode=0o755);os.chown(other,12346,12346)
        try:repair(other)
        except RuntimeError:pass
        else:raise AssertionError('Unknown owner accepted')
        assert other.stat().st_uid==12346
        symlink=root/'link';symlink.symlink_to(other,target_is_directory=True)
        try:repair(symlink)
        except OSError:pass
        else:raise AssertionError('Symlink accepted')
        assert other.stat().st_uid==12346
print('PASS: exact private directory repair, no child changes, unexpected owner/symlink rejected',flush=True)
