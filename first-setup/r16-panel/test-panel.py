#!/usr/bin/env python3
"""Host-only tests with simulated service lifecycle; no API or physical commands."""
import hashlib, json, pathlib, runpy, shutil, sys, tempfile, unittest, zipfile
P=pathlib.Path
old=P(sys.argv.pop(1));out=P(sys.argv.pop(1))
if old.is_dir():
    old_worker=(old/'addons/sick-fish-brand/update-center.py').read_bytes()
else:
    with zipfile.ZipFile(old) as z:
        old_worker=z.read('Alliance-K1Max-CFSC-Release-RC5/addons/sick-fish-brand/update-center.py')
B=out/'U29/K1Max-Guppy-Barracuda-U29.zip'
N=out/'U30/K1Max-Guppy-Barracuda-U30.zip'
def load(raw,file):
    file.write_bytes(raw)
    return runpy.run_path(str(file))['run'].__globals__
def sha(b):return hashlib.sha256(b).hexdigest()
class Harness:
    def __init__(self,d):
        self.data=P(d);self.store=self.data/'private';self.store.mkdir()
        self.run=self.data/'run';self.run.mkdir()
        with zipfile.ZipFile(B) as z:
            self.w=load(z.read('update-center.py'),self.data/'worker.py')
            p=self.w['R16_PATHS']
            self.paths={n:self.data/'live'/n for n in p}
            (self.data/'live').mkdir()
            for n in self.w['UI_FILES']:self.paths[n].write_bytes(z.read(n))
        with zipfile.ZipFile(N) as z:
            self.new={n:z.read(n) for n in self.w['R16_PACKAGE']}
        for n in ('cfsc_calibration.py','70_wipe_purge.cfg','setup-wizard.py'):
            if old.is_dir():
                refs={'cfsc_calibration.py':'payload/backend/cfsc_calibration.py','70_wipe_purge.cfg':'optional/K1Max-Macro-Pack-v1/config/70_wipe_purge.cfg','setup-wizard.py':'payload/guppy/setup-wizard.py'}
                self.paths[n].write_bytes((old/refs[n]).read_bytes())
            else:
                refs={'cfsc_calibration.py':'payload/backend/cfsc_calibration.py','70_wipe_purge.cfg':'optional/K1Max-Macro-Pack-v1/config/70_wipe_purge.cfg','setup-wizard.py':'payload/guppy/setup-wizard.py'}
                with zipfile.ZipFile(old) as z:self.paths[n].write_bytes(z.read('Alliance-K1Max-CFSC-Release-RC5/'+refs[n]))
        self.paths['box.cfg'].write_bytes(b'[box]\nretrude_cut_material_length: 40 #keep\nfirst_extrude_length: 25\n')
        self.old={n:p.read_bytes() for n,p in self.paths.items()}
        self.saved=self.data/'offset.vars'
        self.saved.write_bytes(b'[Variables]\nk1_paper_offset = 0.15\nkmax_start_wipe = [122,161,3,4,5,30,35]\n')
        self.savedbytes=self.saved.read_bytes()
        self.vars={'k1_paper_offset':0.15,'kmax_start_wipe':[122,161,3,4,5,30,35]}
        self.live=True;self.gui=True;self.busy=False;self.failed=False;self.events=[]
        self.w.update(DATA=self.data,STORE=self.store,RUN=self.run,R16_PATHS=self.paths,
                      r16_native=lambda:None,r16_preflight=self.preflight,
                      r16_processes=lambda:['1'] if self.live else [],
                      ui_running=lambda:self.gui,r16_stop_live=self.stop,
                      r16_service=self.service,r16_runtime=self.runtime,ui_start=self.start,
                      report=lambda *a,**k:None)
    def preflight(self):
        self.w['r16_baseline']()
        if self.busy:raise RuntimeError('Printer busy')
        return self.vars
    def stop(self,guarded=False):
        if self.busy:raise RuntimeError('Printer busy')
        self.gui=False;self.live=False;self.events.append('stop')
    def service(self,action):
        assert action=='start'
        assert self.paths['70_wipe_purge.cfg'].read_bytes()!=self.w['R16_GUARD']
        self.live=True;self.events.append('start')
    def runtime(self,expect_new,variables=None):
        self.events.append(('ready',expect_new))
        if expect_new and self.failed:raise RuntimeError('injected startup failure')
        if expect_new:
            for n,b in self.new.items():assert self.paths[n].read_bytes()==b
            assert self.paths['box.cfg'].read_bytes()==self.old['box.cfg'].replace(b'40',b'35')
        if variables is not None:assert variables==self.vars
    def start(self,worker):self.gui=True;self.events.append('screen')
    def apply(self):self.w['r16_apply'](N)
    def record(self):return json.loads((self.store/'r16-migration.json').read_text())
    def original(self):
        assert {n:p.read_bytes() for n,p in self.paths.items()}==self.old
        assert self.saved.read_bytes()==self.savedbytes
class Tests(unittest.TestCase):
    def fixture(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);return Harness(d.name)
    def test_legacy_bridge(self):
        h=self.fixture()
        w=load(old_worker,h.data/'legacy.py')
        with zipfile.ZipFile(B) as z:
            rows=w['ui_validate'](z,'U28','U29')
            self.assertEqual(set(rows),set(w['UI_FILES']))
            self.assertEqual(rows['guppyscreen']['old'],'a889cfbc60818d48e88597d2a3900e92a3dbd950072c598c11d5073de4058b52')
            self.assertIn(b'Klipper and the screen.',z.read('guppyscreen'))
    def test_success(self):
        h=self.fixture();h.apply()
        self.assertTrue(h.live and h.gui)
        self.assertEqual(h.record()['state'],'installed')
        self.assertEqual(h.saved.read_bytes(),h.savedbytes)
        self.assertEqual(h.events,['stop','start',('ready',True),'screen'])
        self.assertEqual(h.paths['box.cfg'].read_bytes(),h.old['box.cfg'].replace(b'40',b'35'))
        for n,b in h.new.items():self.assertEqual(h.paths[n].read_bytes(),b)
    def test_failed_restart_rolls_back(self):
        h=self.fixture();h.failed=True
        with self.assertRaisesRegex(RuntimeError,'injected'):h.apply()
        self.assertEqual(h.record()['state'],'restored');h.original()
        self.assertTrue(h.live and h.gui)
    def test_interrupted_guard_recovery(self):
        h=self.fixture()
        original=h.w['r16_copy']
        def interrupted(src,dst):
            original(src,dst)
            if dst==h.paths['cfsc_calibration.py']:raise KeyboardInterrupt()
        h.w['r16_copy']=interrupted
        with self.assertRaises(KeyboardInterrupt):h.apply()
        self.assertEqual(h.paths['70_wipe_purge.cfg'].read_bytes(),h.w['R16_GUARD'])
        self.assertFalse(h.live)
        # Simulate a new invocation using the installed worker (old or new).
        h.w['r16_copy']=original
        h.w['r16_restore']()
        self.assertEqual(h.record()['state'],'restored');h.original()
    def test_new_worker_can_recover(self):
        h=self.fixture();h.apply()
        rec=h.record();rec['state']='committed'
        (h.store/'r16-migration.json').write_text(json.dumps(rec))
        # Load actual U30 worker, retain mock runtime and fixed paths.
        final=load(h.paths['update-center.py'].read_bytes(),h.data/'final.py')
        keys=('DATA','STORE','RUN','R16_PATHS','r16_native','r16_preflight','r16_processes',
              'ui_running','r16_stop_live','r16_service','r16_runtime','ui_start','report')
        final.update({k:h.w[k] for k in keys})
        final['r16_restore']();h.original()
    def test_busy_and_edited_refusal(self):
        h=self.fixture();h.busy=True
        with self.assertRaisesRegex(RuntimeError,'busy'):h.apply()
        h.original();self.assertFalse(h.events)
        h.busy=False;h.paths['70_wipe_purge.cfg'].write_bytes(b'edited')
        with self.assertRaisesRegex(RuntimeError,'Unsupported'):h.apply()
        self.assertEqual(h.paths['70_wipe_purge.cfg'].read_bytes(),b'edited')
    def test_bad_archive_refusal(self):
        h=self.fixture();q=h.data/'bad.zip'
        with zipfile.ZipFile(N) as z,zipfile.ZipFile(q,'w') as d:
            for n in z.namelist():d.writestr(n,b'changed' if n=='cfsc_calibration.py' else z.read(n))
        with self.assertRaisesRegex(RuntimeError,'member changed'):h.w['r16_apply'](q)
        h.original();self.assertFalse(h.events)
    def test_ambiguous_cut_refusal(self):
        h=self.fixture();h.paths['box.cfg'].write_bytes(b'retrude_cut_material_length: 40\nretrude_cut_material_length: 35\n')
        with self.assertRaisesRegex(RuntimeError,'not unique'):h.apply()
        self.assertFalse(h.events)
    def test_later_edit_protected(self):
        h=self.fixture();h.apply()
        rec=h.record();rec['state']='committed';(h.store/'r16-migration.json').write_text(json.dumps(rec))
        h.paths['box.cfg'].write_bytes(b'new edit')
        with self.assertRaisesRegex(RuntimeError,'Later edit'):h.w['r16_restore']()
        self.assertEqual(h.paths['box.cfg'].read_bytes(),b'new edit')
if __name__=='__main__':unittest.main(verbosity=2)
