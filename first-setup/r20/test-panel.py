import hashlib,json,pathlib,sys,tempfile,unittest,zipfile
from unittest.mock import patch
P=pathlib.Path;baseline=P(sys.argv[1]);panels=P(sys.argv[2]);root='Alliance-K1Max-CFSC-Release-RC5/'
with zipfile.ZipFile(baseline) as z:
    old=z.read(root+'addons/sick-fish-brand/update-center.py')
    oldcal=z.read(root+'payload/backend/cfsc_calibration.py')
    oldlab=z.read(root+'payload/backend/cfsc_tip_lab.py')
    stock=z.read(root+'optional/Alliance-Tip-Profiles-R1.py')
with zipfile.ZipFile(panels/'U36/K1Max-Guppy-Barracuda-U36.zip') as z:u36=z.read('update-center.py')
with zipfile.ZipFile(panels/'U37/K1Max-Guppy-Barracuda-U37.zip') as z:
    u37=z.read('update-center.py');cal=z.read('cfsc_calibration.py')
def load(raw,name):
    n={'__name__':'test','__file__':str(name)}
    exec(compile(raw,str(name),'exec'),n);return n
class TestPanel(unittest.TestCase):
    def test_bridge(self):
        w=load(old,'/tmp/update-center.py')
        with zipfile.ZipFile(panels/'U36/K1Max-Guppy-Barracuda-U36.zip') as z:
            plan=w['ui_validate'](z,'U35','U36')
            self.assertEqual(plan['guppyscreen']['old'],plan['guppyscreen']['new'])
            self.assertEqual(plan['binary.sha256']['old'],plan['binary.sha256']['new'])
            self.assertEqual(plan['update-center.py']['old'],hashlib.sha256(old).hexdigest())
        with zipfile.ZipFile(panels/'U37/K1Max-Guppy-Barracuda-U37.zip') as z:
            with self.assertRaises(RuntimeError):w['ui_validate'](z,'U36','U37')
    def transaction(self,already,base=None):
        with tempfile.TemporaryDirectory() as td:
            d=P(td);p=d/'update-center.py';p.write_bytes(u36);w=load(u36,p)
            with zipfile.ZipFile(panels/'U37/K1Max-Guppy-Barracuda-U37.zip') as z:
                self.assertEqual(w['backend_payload'](z),(cal,u37))
            caldir=d/'GuppyScreen-CFS-C-Calibrator';caldir.mkdir()
            c=caldir/'cfsc_calibration.py';c.write_bytes(cal if already else (base or oldcal))
            l=caldir/'cfsc_tip_lab.py';l.write_bytes(oldlab)
            cfg=d/'printer_data/config/form_tip.json';cfg.parent.mkdir(parents=True)
            data=json.loads(load(stock,d/'profiles.py')['PROFILE'])
            # Exercise a customized profile. Even legacy/default values must
            # not migrate during this narrow maintenance update.
            data['Generic PLA-Silk']=[-30,900,1,-20]
            data['Generic PLA']=[-10,6000,8,0,2,300,2,0,-10,3600,3,0,-40,6000,0,0,-40,6000,0,0,-19,6000,0,0]
            profile=json.dumps(data,indent=2).encode()+b'\n'
            cfg.write_bytes(profile);cfg.chmod(0o640);attrs=cfg.stat()
            store=d/'store';store.mkdir()
            (store/'r19-backend.json').write_text('{"state":"installed"}')
            (store/'r18-backend.json').write_text('{"state":"installed"}')
            count=[]
            def status():
                return dict(lab_version=3,available=True,can_edit=True,dirty=False,external_change=False,profiles=data)
            w.update(DATA=d,STORE=store,backend_idle=status,report=lambda *a,**kw:None)
            original_sha=w['sha']
            def sha(path):
                if path.name=='virtual_sdcard.pyc':return '77d1aa01a28557eea3d84eb72d2600ad99ce90ab537306c9dd927861285edc67'
                if path.name=='print_stats.pyc':return '4daae69d84a7accfe3bf0a879b4adf85e90720a5cbb7b6390af0ad3234b57ca2'
                return original_sha(path)
            original_read=P.read_text
            def read_text(path,*args,**kw):
                if str(path)=='/etc/version':return 'K1MAX_V1.1.0.27.20260703'
                return original_read(path,*args,**kw)
            w['sha']=sha
            with patch.object(P,'read_text',read_text),patch.object(w['subprocess'],'check_call',side_effect=lambda *a,**kw:count.append(a)):
                w['backend_apply'](panels/'U37/K1Max-Guppy-Barracuda-U37.zip')
            self.assertEqual(c.read_bytes(),cal);self.assertEqual(p.read_bytes(),u37)
            self.assertEqual(cfg.read_bytes(),profile)
            st=cfg.stat()
            self.assertEqual((st.st_uid,st.st_gid,st.st_mode,st.st_ino,st.st_mtime_ns),(attrs.st_uid,attrs.st_gid,attrs.st_mode,attrs.st_ino,attrs.st_mtime_ns))
            self.assertEqual(len(count),0 if already else 1)
            self.assertEqual(json.loads((store/'r20-backend.json').read_text())['state'],'installed')
            self.assertEqual((store/'r18-backend.json').read_text(),'{"state":"installed"}')
    def test_apply_only_calibrator_and_worker(self):self.transaction(False)
    def test_already_installed_no_restart(self):self.transaction(True)
if __name__=='__main__':unittest.main(argv=[sys.argv[0]],verbosity=2)
