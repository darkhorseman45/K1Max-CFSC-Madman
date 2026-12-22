import unittest,tempfile,pathlib,os,shutil,sys,runpy,zipfile
from unittest.mock import patch, Mock
import ota,build
P=pathlib.Path
SRC=P(os.environ['STOCK_IMG'])
class Test(unittest.TestCase):
    def test_stock(self):
        r=ota.inspect(SRC,True)
        self.assertEqual(r['size'],161629288)
        self.assertEqual(r['records'][4]['length'],153448448)
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d)
            ota.extract_stock(SRC,p/'rootfs')
            r=ota.pack_candidate(SRC,p/'rootfs',p/'a.candidate')
            self.assertEqual(r['sha256'],ota.STOCK)
            # Test schema with a longer, padded rootfs only for container parsing.
            with (p/'rootfs').open('ab') as f:f.write(b'\0'*4096)
            r=ota.pack_candidate(SRC,p/'rootfs',p/'b.candidate')
            self.assertEqual(r['size'],161629288+4096)
            self.assertEqual(r['records'][:4],ota.inspect(SRC)['records'][:4])
    def test_custom_distribution_version(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d)
            ota.extract_stock(SRC,p/'rootfs')
            r=ota.pack_candidate(SRC,p/'rootfs',p/'alliance.candidate',ota.ALLIANCE_VERSION)
            self.assertEqual(r['filename'],ota.ALLIANCE_NAME)
            self.assertNotEqual(r['version'],ota.VERSION)
            base=ota.inspect(SRC)
            for a,b in zip(r['records'],base['records']):
                self.assertEqual(a,dict(b,name=b['name'].replace(ota.VERSION,ota.ALLIANCE_VERSION)))
            self.assertEqual(r['squashfs_bytes_used'],base['squashfs_bytes_used'])
            self.assertRaises(RuntimeError,ota.inspect,p/'alliance.candidate',True)
            self.assertRaises(RuntimeError,ota.pack_candidate,SRC,p/'rootfs',p/'bad.candidate','V9.9.9.99')
    def test_damage(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d)/'corrupt'
            shutil.copyfile(SRC,p)
            with p.open('r+b') as f:f.seek(0x7cd500); f.write(b'\xff')
            with self.assertRaisesRegex(RuntimeError,'Payload CRC'): ota.inspect(p)
    def test_hook(self):
        old=b'#!/bin/sh\ncase "$1" in\nstart)\n  true;;\nesac\nexit $?\n'
        h=build.add_hook(old)
        self.assertIn(b'/usr/data/patch.sh',h)
        self.assertIn(b'/usr/deplibs/alliance-usb/first-boot.py',h)
        self.assertIn(b'finish-usb.py </dev/null >>/tmp/alliance-usb-completion.log',h)
        self.assertRaises(RuntimeError,build.add_hook,h)
    def test_unpack(self):
        f=runpy.run_path(str(P(__file__).with_name('first-boot.py')))
        with tempfile.TemporaryDirectory() as d:
            p=P(d); z=p/'release.zip'; out=p/'out'; out.mkdir()
            with zipfile.ZipFile(z,'w') as a:a.writestr('Alliance-K1Max-CFSC-Release-RC5/one.txt','yes')
            f['unpack'](z,out)
            self.assertEqual((out/'one.txt').read_text(),'yes')
            with zipfile.ZipFile(z,'w') as a:a.writestr('Alliance-K1Max-CFSC-Release-RC5/../bad','bad')
            with self.assertRaises(RuntimeError):f['unpack'](z,out)
    def test_full_stock_activation_sequence(self):
        f=runpy.run_path(str(P(__file__).with_name('first-boot.py')))
        g=f['activate_extras'].__globals__
        calls=[]; states=[]
        from io import BytesIO
        def run(*args):calls.append(tuple(map(str,args)))
        def request(*args,**kwargs):
            return BytesIO(b'{"result":{"status":{"alliance_plr":{"active":true}}}}')
        with patch.dict(g, {'run':run,'write_state':states.append,'verify_startup':lambda:None,
                            'digest':lambda p:'known','urlopen':request}), patch('runpy.run_path',return_value={'HASHES':{'native.pyc':'known'},'EXTRAS':P('/test')}):
            f['activate_extras']()
        self.assertEqual(sum(c[-1]=='restart' for c in calls),1)
        self.assertTrue(any(c[-1]=='seed-fresh' for c in calls))
        self.assertTrue(any(c[-1]=='install' and 'Alliance-PLR' in c[-2] for c in calls))
        self.assertTrue(calls[-1][-1].endswith('start-passive.sh'))
        self.assertEqual(states[-1],'complete')
    def test_incompatible_optional_recovery(self):
        f=runpy.run_path(str(P(__file__).with_name('first-boot.py')))
        g=f['activate_extras'].__globals__;calls=[];states=[]
        with patch.dict(g,{'run':lambda *args:calls.append(tuple(map(str,args))),'write_state':states.append,'verify_startup':lambda:None,'digest':lambda p:'different'}), patch('runpy.run_path',return_value={'HASHES':{'native.pyc':'known'},'EXTRAS':P('/test')}):
            f['activate_extras']()
        self.assertFalse(any('Alliance-PLR' in c[-2] for c in calls))
        self.assertIn('review:', states[-1])
        self.assertTrue(calls[-1][-1].endswith('start-passive.sh'))
    def test_usb_finish_exact_image_match(self):
        finish=runpy.run_path(str(P(__file__).with_name('finish-usb.py')))
        with tempfile.TemporaryDirectory() as d:
            p=P(d); root=p/'active'; image=p/ota.ALLIANCE_NAME
            ota.extract_stock(SRC,root)
            candidate=p/'test.candidate'
            ota.pack_candidate(SRC,root,candidate,ota.ALLIANCE_VERSION)
            candidate.rename(image)
            self.assertTrue(finish['matches'](image,root))
            with root.open('r+b') as f:f.seek(100);b=f.read(1);f.seek(100);f.write(bytes((b[0]^1,)))
            self.assertFalse(finish['matches'](image,root))
            with root.open('r+b') as f:f.seek(100);f.write(b)
            with patch('os.sync'):
                self.assertTrue(finish['retire'](image,root))
            self.assertFalse(image.exists())
            self.assertTrue(image.with_suffix('.installed').is_file())
            shutil.copyfile(image.with_suffix('.installed'),image)
            with patch('os.sync'):
                self.assertTrue(finish['retire'](image,root))
            self.assertTrue(image.with_name(image.stem+'-2.installed').is_file())
            self.assertTrue(image.with_suffix('.installed').is_file())
    def test_usb_mount_selection(self):
        finish=runpy.run_path(str(P(__file__).with_name('finish-usb.py')))
        disk,usb=finish['scan']('/dev/mmcblk0p7 /usr/deplibs squashfs ro,relatime 0 0\n/dev/sda1 /media/creality/sda1 vfat rw 0 0\n/dev/sdb1 /media/creality/sdb1 vfat ro 0 0\n/dev/mmcblk0p10 /usr/data ext4 rw 0 0')
        self.assertEqual(str(disk),'/dev/mmcblk0p7')
        self.assertEqual(usb,[P('/media/creality/sda1')])
    def test_usb_finish_waits_without_update_marker(self):
        finish=runpy.run_path(str(P(__file__).with_name('finish-usb.py')))
        g=finish['main'].__globals__
        with tempfile.TemporaryDirectory() as d:
            usb=P(d); image=usb/finish['NAME']; image.touch()
            active=P('/dev/mmcblk0p7')
            with patch.dict(g,{'scan':Mock(side_effect=[(active,[]),(active,[]),(active,[usb])]),'retire':Mock()}), patch.object(P,'read_text',return_value='K1MAX_V1.1.0.27.20260703'), patch.object(P,'exists',return_value=False), patch.object(P,'is_block_device',return_value=True), patch('os.geteuid',return_value=0), patch('time.sleep') as wait:
                finish['main']()
                self.assertEqual(wait.call_count,2)
                g['retire'].assert_called_once_with(image,active)
    def test_usb_finish_bounded_absent_mount(self):
        finish=runpy.run_path(str(P(__file__).with_name('finish-usb.py')))
        g=finish['main'].__globals__
        active=P('/dev/mmcblk0p7')
        with patch.dict(g,{'scan':Mock(return_value=(active,[])),'retire':Mock()}), patch.object(P,'read_text',return_value='K1MAX_V1.1.0.27.20260703'), patch.object(P,'exists',return_value=False), patch.object(P,'is_block_device',return_value=True), patch('os.geteuid',return_value=0), patch('time.sleep') as wait:
            finish['main']()
            self.assertEqual(wait.call_count,11)
            g['retire'].assert_not_called()
if __name__=='__main__': unittest.main()
