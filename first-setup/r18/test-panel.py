import hashlib,json,pathlib,runpy,sys,tempfile,unittest,zipfile,types
from unittest.mock import patch
P=pathlib.Path; baseline=P(sys.argv[1]); panels=P(sys.argv[2]); root='Alliance-K1Max-CFSC-Release-RC5/'
with zipfile.ZipFile(baseline) as z:
    old=z.read(root+'addons/sick-fish-brand/update-center.py')
    oldcal=z.read(root+'payload/backend/cfsc_calibration.py')
    oldlab=z.read(root+'payload/backend/cfsc_tip_lab.py')
    stock=z.read(root+'optional/Alliance-Tip-Profiles-R1.py')
with zipfile.ZipFile(panels/'U32/K1Max-Guppy-Barracuda-U32.zip') as z:
    u32=z.read('update-center.py')
with zipfile.ZipFile(panels/'U33/K1Max-Guppy-Barracuda-U33.zip') as z:
    u33=z.read('update-center.py');cal=z.read('cfsc_calibration.py')
def load(raw,name):
    n={'__name__':'test','__file__':str(name)};exec(compile(raw,str(name),'exec'),n);return n
class TestPanel(unittest.TestCase):
    def test_bridge(self):
        w=load(old,'/tmp/update-center.py')
        with zipfile.ZipFile(panels/'U32/K1Max-Guppy-Barracuda-U32.zip') as z:
            plan=w['ui_validate'](z,'U31','U32')
            self.assertEqual(plan['guppyscreen']['old'],plan['guppyscreen']['new'])
            self.assertEqual(plan['binary.sha256']['old'],plan['binary.sha256']['new'])
            self.assertEqual(plan['update-center.py']['old'],hashlib.sha256(old).hexdigest())
        with zipfile.ZipFile(panels/'U33/K1Max-Guppy-Barracuda-U33.zip') as z:
            with self.assertRaises(RuntimeError):w['ui_validate'](z,'U32','U33')
    def test_backend(self):
        with tempfile.TemporaryDirectory() as td:
            folder=P(td);p=folder/'update-center.py';p.write_bytes(u32);w=load(u32,p)
            with zipfile.ZipFile(panels/'U33/K1Max-Guppy-Barracuda-U33.zip') as z:
                self.assertEqual(w['backend_payload'](z),(cal,u33))
            a=load(stock,folder/'profiles.py'); data=json.loads(a['PROFILE'])
            new,_=w['backend_migrate'](data)
            self.assertEqual(new['Generic PLA-Silk'],[-40.,3600.,0.,-14.,1.,225.,2.,0.,-26.,500.,0.,-22.])
            self.assertEqual(new['Generic PLA'],[-10,6000,8,-12,2,300,2,0,-10,3600,3,0,-40,480,0,0,-40,480,0,0,-19,480,0,0])
            self.assertEqual({k:v for k,v in data.items() if k not in ('Generic PLA','Generic PLA-Silk')},{k:v for k,v in new.items() if k not in ('Generic PLA','Generic PLA-Silk')})
            lab=load(oldlab,folder/'cfsc_tip_lab.py');lab['validate'](new)
            new['Generic PLA-Silk']=[-30,900,1,-20];new['Generic PLA']=[-25,900,1,0]
            self.assertEqual(w['backend_migrate'](new)[0],new)
    def test_transaction(self):
        with tempfile.TemporaryDirectory() as td:
            d=P(td); p=d/'update-center.py';p.write_bytes(u32);w=load(u32,p)
            caldir=d/'GuppyScreen-CFS-C-Calibrator';caldir.mkdir()
            c=caldir/'cfsc_calibration.py';c.write_bytes(oldcal)
            l=caldir/'cfsc_tip_lab.py';l.write_bytes(oldlab)
            cfg=d/'printer_data/config/form_tip.json';cfg.parent.mkdir(parents=True)
            oldprofile=load(stock,d/'profiles.py')['PROFILE']
            cfg.write_bytes(oldprofile);store=d/'store';store.mkdir()
            lab=load(oldlab,l)
            initial=json.loads(oldprofile);expected=w['backend_migrate'](initial)[0]
            count=[]
            def status():
                return dict(lab_version=3,available=True,can_edit=True,dirty=False,external_change=False,profiles=expected if count else initial)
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
            import os,pwd
            with patch.object(P,'read_text',read_text),patch.object(pwd,'getpwnam',return_value=types.SimpleNamespace(pw_uid=os.getuid(),pw_gid=os.getgid())),patch.object(w['subprocess'],'check_call',side_effect=lambda *a,**kw:count.append(a)):
                w['backend_apply'](panels/'U33/K1Max-Guppy-Barracuda-U33.zip')
            self.assertEqual(c.read_bytes(),cal);self.assertEqual(p.read_bytes(),u33);self.assertEqual(json.loads(cfg.read_bytes()),expected)
            self.assertEqual(len(count),1);self.assertEqual(json.loads((store/'r18-backend.json').read_text())['state'],'installed')
if __name__=='__main__':unittest.main(argv=[sys.argv[0]],verbosity=2)
