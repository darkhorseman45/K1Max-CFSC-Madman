"""No network or printer interaction."""
import importlib.util, json, pathlib, tempfile, unittest, zipfile, hashlib, tracemalloc, stat
P=pathlib.Path
spec=importlib.util.spec_from_file_location('release',str(P(__file__).resolve().parents[1]/'install-release.py'))
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
class Test(unittest.TestCase):
    def z(self,d,version='v1.38.2',extra=None):
        f=P(d)/'a.zip'
        with zipfile.ZipFile(f,'w') as z:
            z.writestr('release_info.json',json.dumps({'project_name':'fluidd','project_owner':'fluidd-core','version':version}))
            z.writestr('index.html','<head></head>')
            z.writestr('config.json','{}')
            if extra:z.writestr(extra,'bad')
        return f
    def test_good(self):
        with tempfile.TemporaryDirectory() as d: self.assertIn('index.html',r.archive_entries(self.z(d)))
    def test_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):r.archive_entries(self.z(d,extra='../bad'))
    def test_version(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):r.archive_entries(self.z(d,'v1.37.6'))
    def test_no_vendor(self):
        self.assertEqual(list(r.PACKAGE.rglob('*.pyc')),[]) if not list(r.PACKAGE.rglob('__pycache__')) else self.assertFalse(any('native-box_control.pyc'==p.name for p in r.PACKAGE.rglob('*.pyc')))
    def test_wrong_native_fingerprint(self):
        with self.assertRaises(RuntimeError):r.native_check(b'not-native')
    def test_streaming_archive_and_digest(self):
        with tempfile.TemporaryDirectory() as d:
            f=self.z(d)
            chunk=b'xyz0'*16384
            expected=hashlib.sha256()
            with zipfile.ZipFile(f,'a',compression=zipfile.ZIP_DEFLATED) as z:
                with z.open('assets/large.bin','w') as item:
                    for _ in range(256):
                        item.write(chunk)
                        expected.update(chunk)
            tracemalloc.start()
            try:
                entries=r.archive_entries(f)
                self.assertIsInstance(entries['assets/large.bin'],zipfile.ZipInfo)
                r.extract_fluidd(f,entries,P(d)/'out')
                self.assertEqual(r.file_sha(P(d)/'out/assets/large.bin'),expected.hexdigest())
                _,peak=tracemalloc.get_traced_memory()
                self.assertLess(peak,3*1024*1024,'Unexpected memory peak')
            finally:
                tracemalloc.stop()
    def test_zip_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            f=self.z(d)
            with zipfile.ZipFile(f,'a') as z:
                entry=zipfile.ZipInfo('assets/bad')
                entry.create_system=3
                entry.external_attr=(stat.S_IFLNK|0o777)<<16
                z.writestr(entry,'/etc/passwd')
            with self.assertRaises(RuntimeError):r.archive_entries(f)
    def test_rc4_screen(self):
        guppy=r.PACKAGE/'payload/guppy'
        self.assertEqual(r.file_sha(guppy/'guppyscreen'),'1150a468bc831859da951f09b7a52eda97ecb682ab3dde93d2ad896ba74b217f')
        self.assertEqual((guppy/'binary.sha256').read_text().split()[0],r.file_sha(guppy/'guppyscreen'))
        self.assertEqual(json.loads((guppy/'guppyconfig.json').read_text())['display_sleep_sec'],-1)
        for css in (guppy/'mirror.css',r.PACKAGE/'payload/fluidd/guppy-screen-link.css'):
            data=css.read_text()
            self.assertEqual(data.count('data:image/png;base64,'),1 if css.name=='mirror.css' else 2)
            self.assertIn('pointer-events: none',data)
        self.assertIn('BEGIN ALLIANCE_HEADER_BUTTON_V2',(r.PACKAGE/'payload/fluidd/guppy-screen-link.css').read_text())
        for n in ('guppy-screen-link.css','guppy-screen-link.js'):
            self.assertEqual((r.PACKAGE/'payload/fluidd'/n).read_bytes(),(guppy/'update-center-tool/patches'/n).read_bytes())
    def test_offset_profile_order(self):
        s=(r.PACKAGE/'profiles/Orca-K1Max-CFSC-Start-Saved-Z.gcode').read_text()
        self.assertEqual(s.count('KMAX_Z_OFFSET_APPLY'),1)
        self.assertLess(s.index('START_PRINT'),s.index('T[initial_no_support_extruder]'))
        self.assertLess(s.index('T[initial_no_support_extruder]'),s.index('G1 Z3.00'))
        self.assertLess(s.index('G1 Z3.00'),s.index('KMAX_Z_OFFSET_APPLY'))
        self.assertLess(s.index('KMAX_Z_OFFSET_APPLY'),s.index('G1 X15.00 Y5.00 Z0.28'))
        self.assertNotIn('SET_GCODE_OFFSET',s)
if __name__=='__main__':unittest.main(verbosity=2)
