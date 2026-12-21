"""Exercise the exact UI package and rollback in a temporary directory."""
import hashlib, importlib.util, json, pathlib, tempfile, unittest, zipfile
from types import SimpleNamespace
from unittest.mock import patch
P=pathlib.Path
ROOT=P(__file__).resolve().parents[1]
def module(name,p):
    spec=importlib.util.spec_from_file_location(name,p)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
a=module('auto_update',ROOT/'runtime/auto-update.py')
b=module('make_ui_update',ROOT/'tools/make-ui-update.py')
class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=P(self.temp.name)
        self.old=self.root/'old';self.new=self.root/'new';self.store=self.root/'store'
        for d in (self.old,self.new,self.store):d.mkdir()
        for d,version in ((self.old,'U17'),(self.new,'U18')):
            (d/'guppyscreen').write_bytes(version.encode()*500)
            (d/'binary.sha256').write_text(a.sha(d/'guppyscreen')+'  guppyscreen\n')
            (d/'update-center.py').write_text("VERSION='"+version+"'\n")
        self.zip=b.make(self.old,self.new,'U17','U18',self.root/'out')
        self.worker=SimpleNamespace(STORE=self.store,VERSION='U17',idle=lambda:None,
            fsync_dir=lambda p:None,atomic_json=lambda p,v:p.write_text(json.dumps(v)),
            json_file=lambda p:json.loads(p.read_text()))
        self.paths={n:self.old/n for n in b.NAMES}
        self.patches=patch.multiple(a,FILES=self.paths,stop=lambda w:None,start=lambda w:None)
        self.patches.start();self.addCleanup(self.patches.stop);self.addCleanup(self.temp.cleanup)
    def test_plan_and_install_restore(self):
        with zipfile.ZipFile(self.zip) as z:
            self.assertEqual(set(a.validate(z,'U17','U18')),set(b.NAMES))
        a.apply(self.worker,self.zip,'U18')
        for n,p in self.paths.items():self.assertEqual(p.read_bytes(),(self.new/n).read_bytes())
        a.restore(self.worker)
        self.assertEqual((self.old/'update-center.py').read_text(),"VERSION='U17'\n")
    def test_wrong_base_and_extra_member(self):
        with zipfile.ZipFile(self.zip) as z:
            with self.assertRaises(RuntimeError):a.validate(z,'U16','U18')
        with zipfile.ZipFile(self.zip,'a') as z:z.writestr('install.sh','bad')
        with zipfile.ZipFile(self.zip) as z:
            with self.assertRaises(RuntimeError):a.validate(z,'U17','U18')
    def test_tampered_installed_baseline(self):
        (self.old/'guppyscreen').write_bytes(b'unknown')
        with self.assertRaises(RuntimeError):a.apply(self.worker,self.zip,'U18')
        self.assertFalse(a.status_file(self.worker).exists())
    def test_failed_start_rolls_back(self):
        calls=[]
        def start(w):
            calls.append(1)
            if len(calls)==1:raise RuntimeError('mock start fail')
        before={n:p.read_bytes() for n,p in self.paths.items()}
        with patch.object(a,'start',start):
            with self.assertRaises(RuntimeError):a.apply(self.worker,self.zip,'U18')
        for n,p in self.paths.items():self.assertEqual(p.read_bytes(),before[n])
        self.assertEqual(self.worker.json_file(a.status_file(self.worker))['state'],'restored')
    def test_restore_refuses_later_edits(self):
        a.apply(self.worker,self.zip,'U18')
        (self.old/'guppyscreen').write_bytes(b'other')
        with self.assertRaises(RuntimeError):a.restore(self.worker)
        self.assertEqual((self.old/'guppyscreen').read_bytes(),b'other')
