import importlib.util, pathlib, tempfile, unittest, types, json, sys, time
from unittest.mock import patch
P=pathlib.Path
spec=importlib.util.spec_from_file_location('wifi',str(P(__file__).resolve().parents[1]/'payload/guppy/wifi_static.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
C={'mode':'static','ip':'192.168.68.60','mask':'255.255.252.0','gateway':'192.168.68.1','dns1':'209.18.47.62','dns2':'209.18.47.63','ssid':'Test'}
class Network:
    def __init__(self):
        self.addr=['192.168.68.58/22'];self.route=[['default','via','192.168.68.1','dev','wlan0']]
        self.client=[1335];self.ops=[];self.conflict=False;self.gateway=True;self.wlan='Test'
    def run(self,*a,**kw):
        self.ops.append(a)
        if a[0].endswith('arping'):
            return types.SimpleNamespace(returncode=int(self.conflict if '-D' in a else not self.gateway),stdout='',stderr='')
        if a[:5]==('ip','-4','addr','show','dev'):
            return types.SimpleNamespace(returncode=0,stdout='\n'.join(' inet '+v+' scope global wlan0' for v in self.addr),stderr='')
        if a[:4]==('ip','-4','route','show'):
            return types.SimpleNamespace(returncode=0,stdout='\n'.join(' '.join(v) for v in self.route),stderr='')
        self.assert_wifi(a)
        if a[2:4]==('addr','add'):self.addr.append(a[4])
        if a[2:4]==('addr','del'):self.addr.remove(a[4])
        if a[2:5]==('route','del','default'):self.route=[v for v in self.route if 'wlan0' not in v]
        if a[2:5]==('route','add','default'):self.route.append(list(a[4:]))
        return types.SimpleNamespace(returncode=0,stdout='',stderr='')
    def assert_wifi(self,a):
        assert 'wlan0' in a and 'eth0' not in a,a
    def stop(self):self.client=[]
    def start(self):
        self.client=[1336];self.addr=['192.168.68.58/22']
        self.route=[['default','via','192.168.68.1','dev','wlan0'],['default','via','10.0.0.1','dev','eth0','metric','100']]
        m.RESOLVER.write_text('nameserver 1.1.1.1 # eth0\nnameserver 209.18.47.62 # wlan0\nnameserver 209.18.47.63 # wlan0\n')
class Test(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=P(self.temp.name);self.net=Network()
        self.resolver=self.root/'resolv';self.resolver.write_text('nameserver 1.1.1.1 # eth0\nnameserver 209.18.47.62 # wlan0\nnameserver 209.18.47.63 # wlan0\n')
        self.link=self.root/'link';self.link.symlink_to(self.resolver)
        self.wpa=self.root/'wpa';self.wpa.touch()
        self.patch=patch.multiple(m,RUN=self.root,PROFILE=self.root/'profile.json',JOURNAL=self.root/'transaction.json',OWNER=self.root/'static-owned.json',RESOLVER=self.resolver,RESOLVER_LINK=self.link,WPA=str(self.wpa),run=self.net.run,clients=lambda:self.net.client.copy(),find_clients=lambda:(self.net.client.copy(),[]),ssid=lambda:self.net.wlan,stop_dhcp=self.net.stop,start_dhcp=self.net.start,printer_idle=lambda:None)
        self.patch.start()
    def tearDown(self):self.patch.stop();self.temp.cleanup()
    def test_network_validation(self):
        self.assertEqual(m.normalize(C)['mask'],'255.255.252.0')
        for k,val in [('mask','0.0.3.255'),('mask','255.0.255.0'),('ip','192.168.71.255'),('ip','192.168.68.0'),('gateway','192.168.72.1'),('ip','192.168.68.1'),('ip','127.0.0.1'),('dns1','1.2.3.4;reboot')]:
            with self.subTest(k=k,val=val),self.assertRaises(RuntimeError):m.normalize(dict(C,**{k:val}))
    def test_native_apply_and_restore(self):
        self.net.route.append(['default','via','10.0.0.1','dev','eth0','metric','100'])
        m.apply_static(C)
        self.assertTrue(m.verify_static(C));self.assertTrue(m.OWNER.exists())
        self.assertIn('nameserver 1.1.1.1 # eth0',self.resolver.read_text())
        self.assertIn(['default','via','10.0.0.1','dev','eth0','metric','100'],self.net.route)
        m.apply_dhcp();self.assertEqual(self.net.addr,['192.168.68.58/22']);self.assertFalse(m.OWNER.exists())
    def test_arp_conflict_no_change(self):
        self.net.conflict=True
        with self.assertRaises(RuntimeError):m.apply_static(C)
        self.assertTrue(self.net.client);self.assertFalse(m.OWNER.exists());self.assertEqual(self.net.addr,['192.168.68.58/22'])
    def test_test_keep(self):
        a=m.Manager();a.handle(dict(C,action='test',id='1'));self.assertEqual(a.phase,'test')
        self.assertFalse(m.PROFILE.exists());self.assertTrue(m.JOURNAL.exists())
        a.handle({'action':'keep','id':'2'});self.assertEqual(m.read_json(m.PROFILE),C)
        self.assertFalse(m.JOURNAL.exists());self.assertTrue(m.verify_static(C))
    def test_timeout(self):
        a=m.Manager();a.handle(dict(C,action='test',id='1'));a.pending['deadline']=0
        a.periodic();self.assertEqual(a.active,m.DEFAULT);self.assertIsNone(a.pending);self.assertEqual(self.net.addr,['192.168.68.58/22'])
        self.assertFalse(m.PROFILE.exists())
    def test_gateway_failure_rolls_back(self):
        a=m.Manager();self.net.gateway=False;a.handle(dict(C,action='test',id='1'))
        self.assertIsNone(a.pending);self.assertEqual(a.active,m.DEFAULT);self.assertTrue(self.net.client);self.assertFalse(m.PROFILE.exists())
    def test_boot_and_change_network(self):
        m.put_json(m.PROFILE,C);a=m.Manager();a.periodic();self.assertTrue(m.verify_static(C))
        self.net.wlan='Other';a.periodic();self.assertEqual(a.active,m.DEFAULT);self.assertTrue(self.net.client)
        self.assertEqual(m.read_json(m.PROFILE),C)
    def test_native_respawn(self):
        m.put_json(m.PROFILE,C);a=m.Manager();a.periodic();self.net.client=[999];a.periodic()
        self.assertEqual(a.active,m.DEFAULT);self.assertEqual(a.blocked,'Test')
        a.periodic();self.assertEqual(a.active,m.DEFAULT);self.assertTrue(self.net.client)
    def test_switch_to_dhcp(self):
        m.put_json(m.PROFILE,C);a=m.Manager();a.periodic()
        a.handle({'action':'test','id':'1','mode':'dhcp','ssid':'Test'})
        self.assertTrue(self.net.client);a.handle({'action':'keep','id':'2'})
        self.assertEqual(m.read_json(m.PROFILE),m.DEFAULT)
    def test_keep_invalid_readback(self):
        a=m.Manager();a.handle(dict(C,action='test',id='1'));self.net.addr=[]
        with self.assertRaises(RuntimeError):a.handle({'action':'keep','id':'2'})
        self.assertFalse(m.PROFILE.exists())
    def test_idle_and_ssid_rejection(self):
        a=m.Manager()
        with self.assertRaises(RuntimeError): a.handle(dict(C,action='test',ssid='Wrong',id='1'))
        with patch.object(m,'printer_idle',side_effect=RuntimeError('busy')):
            with self.assertRaises(RuntimeError): a.handle(dict(C,action='test',id='2'))
        self.assertTrue(self.net.client);self.assertFalse(m.OWNER.exists())
if __name__=='__main__':unittest.main(verbosity=2)
