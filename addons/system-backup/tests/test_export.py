import importlib.util, json, os, pathlib, tempfile, unittest
from unittest.mock import patch
import backup as b
import secure_stream as secure
import recover
spec=importlib.util.spec_from_file_location('backup_ui',pathlib.Path(__file__).resolve().parents[1]/'backup-tool'/'backup-ui.py')
u=importlib.util.module_from_spec(spec);spec.loader.exec_module(u)
class ExportTest(unittest.TestCase):
    def test_export_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d); root=d/'usb';root.mkdir()
            job='backup-20261222-172453-80e826b7'
            source=root/b.ROOT/job;source.mkdir(parents=True)
            dest=d/'fluidd'/'alliance-backups';dest.mkdir(parents=True)
            password='test-only-long-password';salt=secure.new_salt();key=secure.master_key(password,salt)
            names=['mmcblk0p%d.img'%i for i in range(1,10)]+['mmcblk0boot0.img','mmcblk0boot1.img','usr-data.tar']
            members=[b.member(source,n,lambda out:out.write(n.encode()),lambda:None,lambda x:None,key=key) for n in names]
            manifest=dict(format=b.FORMAT,encryption=dict(method='ABK1-AES-256-GCM-PBKDF2-SHA256',salt=salt.hex(),iterations=secure.ITERATIONS),members=members,warnings={},created_utc='test')
            manifest['authentication']=secure.manifest_mac(key,json.dumps(manifest,sort_keys=True,separators=(',',':')).encode())
            (source/'manifest.json').write_text(json.dumps(manifest))
            dev=root.stat().st_dev;mount=dict(id=1,path=str(root),dev=(os.major(dev),os.minor(dev)))
            plan=dict(destinations=[dict(kind='usb',path=str(root),mount=mount)])
            with patch.object(b,'show_plan',return_value=plan),patch.object(b,'mounts',return_value=[mount]),patch.object(b,'mem_available_kb',return_value=50000),patch.object(b,'emit'),patch('check_idle.query'),patch.object(u,'safe_export_dir',return_value=dest):
                with self.assertRaises(ValueError):u.export_backup('usb',job,'wrong-password')
                segment=source/members[0]['segments'][0]['file'];original=segment.read_bytes();segment.write_bytes(b'x'+original[1:])
                with self.assertRaises(RuntimeError):u.export_backup('usb',job,password)
                self.assertEqual(list(dest.iterdir()),[])
                segment.write_bytes(original)
                u.export_backup('usb',job,password)
                self.assertEqual((dest/job/'manifest.json').is_file(),True)
                self.assertEqual(set(p.name for p in (dest/job).iterdir()),{'manifest.json'}|{s['file'] for m in members for s in m['segments']})
                self.assertIn(job,(dest/'index.html').read_text())
                self.assertIn(members[0]['segments'][0]['file'],(dest/'index.html').read_text())
                recover.process(dest/job,password)
                with self.assertRaises(RuntimeError):u.export_backup('usb',job,password)
