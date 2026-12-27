"""Mock only the machine preflight; exercise fresh RC4 staging on temporary files."""
import importlib.util, pathlib, json, zipfile, unittest, tempfile, types, hashlib
from unittest.mock import patch
from types import SimpleNamespace
P=pathlib.Path
ROOT=P(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('installer',ROOT/'install-release.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Tests(unittest.TestCase):
    def test_fresh_stages_current_payload(self):
        with tempfile.TemporaryDirectory() as d:
            data=P(d); cfg=data/'printer_data/config';cfg.mkdir(parents=True)
            originals={'printer.cfg':b'# native printer\n','box.cfg':b'[box]\n','form_tip.json':b'{}'}
            for n,v in originals.items():(cfg/n).write_bytes(v)
            archive=data/'fluidd.zip'
            with zipfile.ZipFile(archive,'w') as z:
                z.writestr('index.html','<html><head></head></html>')
                z.writestr('config.json','{}')
                z.writestr('release_info.json',json.dumps({'project_name':'fluidd','project_owner':'fluidd-core','version':'v1.38.2'}))
            entries=m.archive_entries(archive)
            native=data/'native.pyc';native.write_bytes(b'original firmware bytes')
            fake_header=b'0'*16
            code=compile('pass','fake-native.py','exec')
            import marshal
            raw=fake_header+marshal.dumps(code)
            with patch.multiple(m,DATA=data,BASE=data/'release',GUPPY=data/'guppy',CAL=data/'cal',FLUIDD=data/'fluidd',ACTIVE=native,CFG=cfg), patch.object(m,'check',return_value=(raw,code,6,entries)), patch.object(m.grp,'getgrnam',return_value=SimpleNamespace(gr_gid=0)), patch.object(m.os,'chown'):
                m.install(SimpleNamespace(firmware='1.0.0.27',mode='permanent',remote=True,fluidd=archive))
                self.assertEqual(m.file_sha(m.CAL/'cfsc_calibration.py'),'491c8cedcc7b1c2f3d8a16706b4cd10c996b8b9b78f8ed8a0b1c5d19c06a8635')
                self.assertEqual(m.file_sha(m.GUPPY/'guppyscreen'),'ba32967a3eeb63051155cc8612cd0993aec8fb8d8853028f7e27b6fe4b42a11d')
                self.assertEqual(m.file_sha(m.GUPPY/'update-center-tool/update-center.py'),'704ff02ef059d8dbf6a4dc58aa5fab2f38aa16a9be6478956618e8ebcda1f6a3')
                self.assertEqual((m.GUPPY/'backup-tool/backup-ui.py').read_bytes(),(ROOT/'addons/system-backup/backup-tool/backup-ui.py').read_bytes())
                self.assertEqual((m.GUPPY/'backup-tool').stat().st_mode & 0o777,0o700)
                self.assertEqual((m.GUPPY/'update-center-tool/update-center').stat().st_mode & 0o777,0o700)
                for js in (m.GUPPY/'update-center-tool/patches/guppy-screen-link.js',m.FLUIDD/'guppy-screen-link.js'):
                    self.assertIn(b'BEGIN ALLIANCE_CFS_ENGLISH_V1',js.read_bytes())
                    self.assertIn(b'Sick Fish Barracuda',js.read_bytes())
                self.assertEqual((m.CAL/'cfsc_tip_lab.py').read_bytes(),(ROOT/'payload/backend/cfsc_tip_lab.py').read_bytes())
                self.assertTrue((m.GUPPY/'remote.enabled').is_file())
                self.assertFalse((m.GUPPY/'wifi-network.enabled').exists())
                self.assertTrue((m.GUPPY/'update-center-tool/patches/guppy-index-snippet.html').is_file())
                self.assertEqual((m.CAL/'native-box_control.pyc').read_bytes(),raw)
                self.assertTrue((data/'patch.sh').is_file())
                self.assertTrue((m.GUPPY/'autostart.enabled').is_file())
                self.assertTrue((m.BASE/'enabled').is_file())
                self.assertEqual(native.read_bytes(),b'original firmware bytes')
                for n,v in originals.items():self.assertEqual((cfg/n).read_bytes(),v)
                self.assertNotIn(b'BEGIN MADMAN CUTTER GUARD', (m.CAL/'cfsc_calibration.py').read_bytes())
if __name__=='__main__': unittest.main(verbosity=2)
