import gzip
import io
import json
import os
import pathlib
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import backup as b

class BackupTest(unittest.TestCase):
    def test_segments_and_hash(self):
        with tempfile.TemporaryDirectory() as d:
            data=os.urandom(5000)
            m=b.member(d,'test',lambda out:out.write(data),lambda:None,lambda x:None,limit=512)
            self.assertGreater(len(m['segments']),1)
            self.assertTrue(all(s['size']<=512 for s in m['segments']))
            files=[pathlib.Path(d)/x['file'] for x in m['segments']]
            self.assertEqual(gzip.decompress(b''.join(f.read_bytes() for f in files)),data)
            with files[0].open('r+b') as f:f.seek(10);f.write(b'\x00'*8)
            with self.assertRaises(RuntimeError):b.verify_member(d,m)
    def test_tar_excludes_backups_and_submounts(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            (root/'config').mkdir();(root/'config'/'printer.cfg').write_text('test')
            (root/b.ROOT).mkdir();(root/b.ROOT/'secret').write_text('recursive')
            (root/'nested').mkdir();(root/'nested'/'other').write_text('foreign')
            (root/'alink').symlink_to('config/printer.cfg')
            os.link(root/'config'/'printer.cfg',root/'hardlink')
            out=io.BytesIO()
            b.archive_data(out,lambda:None,lambda n:None,root,{root/'nested'})
            with tarfile.open(fileobj=io.BytesIO(out.getvalue())) as t:
                names=t.getnames()
                self.assertIn('usr/data/config/printer.cfg',names)
                self.assertNotIn('usr/data/'+b.ROOT,names)
                self.assertNotIn('usr/data/nested',names)
                self.assertTrue(t.getmember('usr/data/alink').issym())
                self.assertEqual(t.extractfile('usr/data/hardlink').read(),b'test')
    def test_tar_uses_split_writer(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as folder:
            root=pathlib.Path(root); (root/'large.bin').write_bytes(os.urandom(9000))
            m=b.member(folder,'usr-data.tar',lambda out:b.archive_data(out,lambda:None,lambda n:None,root,set()),lambda:None,lambda x:None,limit=1024)
            raw=gzip.decompress(b''.join((pathlib.Path(folder)/seg['file']).read_bytes() for seg in m['segments']))
            with tarfile.open(fileobj=io.BytesIO(raw)) as t:
                self.assertEqual(t.extractfile('usr/data/large.bin').read(),(root/'large.bin').read_bytes())
    def test_layout_gap_and_partition_validation(self):
        with tempfile.TemporaryDirectory() as d,patch.object(b,'SYS',pathlib.Path(d)):
            root=pathlib.Path(d)
            def make(name,start,size,num):
                x=root/name; x.mkdir();(x/'size').write_text(str(size));(x/'dev').write_text('179:'+str(num))
                if start is not None:(x/'start').write_text(str(start))
            make('mmcblk0',None,1100,0)
            for i in range(1,11):make('mmcblk0p'+str(i),i*100,80,i)
            make('mmcblk0boot0',None,8,16)
            make('mmcblk0boot1',None,8,32)
            lm=b.layout()
            self.assertEqual(len(lm['parts']),10)
            self.assertEqual(len(lm['boot']),2)
            self.assertEqual(sum(x['size'] for x in lm['gaps']),300*512)
            (root/'mmcblk0p2'/'start').write_text('110')
            with self.assertRaises(RuntimeError):b.layout()
    def test_writable_mounts(self):
        self.assertEqual(b.writable_sources([dict(dev=(179,7),opts=['ro'],superopts=['ro']),dict(dev=(179,10),opts=['ro'],superopts=['rw'])]),{(179,10)})
    def test_reviewed_creality_squashfs_mount(self):
        p7=dict(dev=(179,7),root='/',path='/usr/deplibs',fs='squashfs',
                source='/dev/mmcblk0p7',opts=['rw','relatime'],superopts=['ro'])
        self.assertEqual(b.writable_sources([p7]),set())
        self.assertEqual(b.writable_sources([dict(p7,superopts=['rw'])]),{(179,7)})
        self.assertEqual(b.writable_sources([dict(p7,fs='ext4')]),{(179,7)})
        self.assertEqual(b.writable_sources([p7,dict(p7,path='/other')]),{(179,7)})
    def test_reject_fake_usb(self):
        with tempfile.TemporaryDirectory() as d,patch.object(b,'SYS',pathlib.Path(d)):
            self.assertEqual(b.usb_mounts([dict(source='/dev/sda1',root='/',path='/media/creality/sda1',opts=['rw'],superopts=['rw'],fs='vfat',dev=(8,1))]),[])
    def test_short_source_archive_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):
                b.member(d,'broken',lambda out: (_ for _ in ()).throw(RuntimeError('source removed')),lambda:None,lambda x:None,limit=64)

if __name__=='__main__':unittest.main()

class EncryptionTest(unittest.TestCase):
    def test_encrypted_split_roundtrip_wrong_key(self):
        import secure_stream as secure
        with tempfile.TemporaryDirectory() as d:
            data=os.urandom(900000);key=os.urandom(32)
            m=b.member(d,'random',lambda out:out.write(data),lambda:None,lambda x:None,limit=32768,key=key)
            self.assertGreater(len(m['segments']),1)
            enc=b''.join((pathlib.Path(d)/x['file']).read_bytes() for x in m['segments'])
            self.assertTrue(enc.startswith(secure.MAGIC))
            self.assertNotIn(data[:1000],enc)
            out=io.BytesIO()
            b.verify_member(d,m,key=key,output=out)
            self.assertEqual(out.getvalue(),data)
            with self.assertRaises(Exception):b.verify_member(d,m,key=os.urandom(32))
    def test_authentication_blocks_tampering_even_with_updated_sha(self):
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            key=os.urandom(32)
            m=b.member(d,'test',lambda out:out.write(b'hello'*1000),lambda:None,lambda x:None,key=key)
            s=m['segments'][0];p=pathlib.Path(d)/s['file'];data=bytearray(p.read_bytes())
            data[30]^=1;p.write_bytes(data)
            s['sha256']=hashlib.sha256(data).hexdigest()
            with self.assertRaises(Exception):b.verify_member(d,m,key=key)
    def test_truncated_authenticated_terminator(self):
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            key=os.urandom(32)
            m=b.member(d,'test',lambda out:out.write(b'hello'*1000),lambda:None,lambda x:None,key=key)
            s=m['segments'][0];p=pathlib.Path(d)/s['file'];data=p.read_bytes()[:-20];p.write_bytes(data)
            s['size']=len(data);s['sha256']=hashlib.sha256(data).hexdigest()
            with self.assertRaises(Exception):b.verify_member(d,m,key=key)
    def test_confirmed_physical_map(self):
        with tempfile.TemporaryDirectory() as d,patch.object(b,'SYS',pathlib.Path(d)):
            root=pathlib.Path(d)
            def make(name,start,size,minor):
                p=root/name;p.mkdir();(p/'size').write_text(str(size));(p/'dev').write_text('179:'+str(minor))
                if start is not None:(p/'start').write_text(str(start))
            make('mmcblk0',None,b.REVIEWED_DISK,0)
            for i,(start,size) in enumerate(b.REVIEWED_PARTS,1):make('mmcblk0p'+str(i),start,size,i)
            make('mmcblk0boot0',None,8192,16);make('mmcblk0boot1',None,8192,32)
            lm=b.layout()
            self.assertEqual(lm['disk_size'],7820083200)
            self.assertEqual(lm['parts'][-1]['start'],1488896*512)
            self.assertEqual(lm['gaps'][0]['size'],1048576)
            self.assertEqual(len(lm['gaps']),2)
            self.assertEqual(sum(x['size'] for x in lm['gaps']),5760*512)
    def test_pc_manifest_roundtrip(self):
        import secure_stream as secure
        import recover
        with tempfile.TemporaryDirectory() as source,tempfile.TemporaryDirectory() as output:
            source=pathlib.Path(source); output=pathlib.Path(output)/'new'
            password='test-only-long-password';salt=secure.new_salt();key=secure.master_key(password,salt)
            members=[]
            names=['mmcblk0p%d.img'%i for i in range(1,10)]+['mmcblk0boot0.img','mmcblk0boot1.img','usr-data.tar']
            for name in names:
                members.append(b.member(source,name,lambda out:out.write(name.encode()),lambda:None,lambda x:None,key=key))
            manifest=dict(format=b.FORMAT,encryption=dict(method='ABK1-AES-256-GCM-PBKDF2-SHA256',salt=salt.hex(),iterations=secure.ITERATIONS),members=members,warnings={})
            manifest['authentication']=secure.manifest_mac(key,json.dumps(manifest,sort_keys=True,separators=(',',':')).encode())
            (source/'manifest.json').write_text(json.dumps(manifest))
            with self.assertRaises(ValueError):recover.load_manifest(source,'wrong')
            recover.process(source,password,output)
            self.assertEqual((output/'mmcblk0p1.img').read_bytes(),b'mmcblk0p1.img')
            manifest['members'][0]['name']='bad'
            (source/'manifest.json').write_text(json.dumps(manifest))
            with self.assertRaises(ValueError):recover.load_manifest(source,password)

