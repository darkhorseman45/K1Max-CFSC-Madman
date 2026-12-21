#!/usr/bin/env python3
"""Madman U7: local-only Wi-Fi IPv4 manager. Native association and eth0 untouched."""
import fcntl
import ipaddress
import json
import os
from pathlib import Path
import re
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time

import importlib.util
sys.dont_write_bytecode=True

BASE = Path(__file__).resolve().parent
RUN = Path('/tmp/guppy-ip-config')
PROFILE = BASE / 'wifi-ip-profile.json'
JOURNAL = RUN / 'transaction.json'
OWNER = RUN / 'static-owned.json'
IFACE = 'wlan0'
RESOLVER = Path('/usr/data/resolv.conf')
RESOLVER_LINK=Path('/etc/resolv.conf')
WPA = '/var/run/wpa_supplicant/wlan0'
DHCP = '/sbin/udhcpc'
TEST_SECONDS = 120
FIELDS = ('ip', 'mask', 'gateway', 'dns1', 'dns2')
DEFAULT = {'mode': 'dhcp'}
LIVE_KEYS = ('ip', 'mask', 'gateway', 'dns1', 'dns2')

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def atomic(path, data, mode=0o600, owner=None):
    path = Path(path)
    fd, name = tempfile.mkstemp(prefix='.guppy-ip-', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fchmod(f.fileno(), mode)
            if owner is not None:os.fchown(f.fileno(),*owner)
            os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)

def put_json(path, obj):
    atomic(path, json.dumps(obj, ensure_ascii=True, separators=(',', ':')).encode())

def read_json(path, default=None):
    try:
        with path.open('rb') as f:
            raw = f.read(16385)
        need(len(raw) <= 16384, 'Oversize local settings')
        value = json.loads(raw)
        need(isinstance(value, dict), 'Invalid local settings')
        return value
    except FileNotFoundError:
        return default

def normalize(request):
    """Only canonical IPv4 literals; never used in a shell."""
    mode = request.get('mode')
    need(mode in ('dhcp', 'static'), 'Choose DHCP or static IPv4')
    if mode == 'dhcp':
        return dict(DEFAULT)
    try:
        ip = ipaddress.IPv4Address(request['ip'])
        mask = str(ipaddress.IPv4Address(request['mask']))
        # A netmask beginning with zero is interpreted as a hostmask by
        # ipaddress; only accept the literal contiguous network mask.
        net = ipaddress.IPv4Network((str(ip), mask), strict=False)
        need(str(net.netmask) == mask and 8 <= net.prefixlen <= 30,
             'Use a contiguous IPv4 subnet mask (/8 through /30)')
        gateway = ipaddress.IPv4Address(request['gateway'])
        def valid(a):
            return not (a.is_unspecified or a.is_multicast or a.is_loopback or
                        a.is_link_local or a.is_reserved or int(a) == 0xffffffff)
        need(valid(ip) and valid(gateway) and ip in net and gateway in net and
             ip not in (net.network_address, net.broadcast_address) and
             gateway not in (net.network_address, net.broadcast_address, ip),
             'IP and gateway must be distinct usable addresses in the same subnet')
        dns = []
        for f in ('dns1', 'dns2'):
            v = request.get(f, '')
            if v:
                a = ipaddress.IPv4Address(v)
                need(valid(a), 'Invalid DNS server')
                dns.append(str(a))
            else:
                dns.append('')
    except (KeyError, TypeError, ValueError):
        raise RuntimeError('Enter valid IPv4 address, subnet mask, gateway and DNS')
    return {'mode': 'static', 'ip': str(ip), 'mask': mask,
            'gateway': str(gateway), 'dns1': dns[0], 'dns2': dns[1]}

def prefix(cfg):
    return ipaddress.IPv4Network(('0.0.0.0', cfg['mask'])).prefixlen

def run(*argv, timeout=5, check=True):
    p = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, timeout=timeout)
    if check and p.returncode != 0:
        raise RuntimeError('%s failed: %s' % (argv[0], p.stderr.strip()[:180]))
    return p

def ssid():
    """Read only STATUS from the existing native wpa control socket."""
    local = str(RUN / 'wpa-status.sock')
    s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    try:
        try:
            os.unlink(local)
        except FileNotFoundError:
            pass
        s.bind(local)
        s.settimeout(1.0)
        s.connect(WPA)
        s.send(b'STATUS')
        fields = dict(x.split('=', 1) for x in s.recv(8192).decode('utf-8', 'replace').splitlines() if '=' in x)
        return fields.get('ssid', '') if fields.get('wpa_state') == 'COMPLETED' else ''
    except (OSError, ValueError):
        return ''
    finally:
        s.close()
        try:
            os.unlink(local)
        except FileNotFoundError:
            pass

def find_clients():
    """Exact native invocation from Tony's diagnostic; no pidof/killall."""
    matching, unknown = [], []
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            a = (proc/'cmdline').read_bytes().rstrip(b'\0').split(b'\0')
            if not a or os.path.basename(a[0]) != b'udhcpc':
                continue
            if b'wlan0' not in a and b'-iwlan0' not in a:
                continue
            if a[1:] == [b'-i', b'wlan0']:
                matching.append(int(proc.name))
            else:
                unknown.append(int(proc.name))
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
    return matching, unknown

def clients():
    matching, unknown = find_clients()
    need(not unknown, 'Unexpected WLAN DHCP invocation; native networking left unchanged')
    return matching

def stop_dhcp():
    for pid in clients():
        # Re-check immediately before signaling to avoid targeting another client.
        if pid in clients():
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    for _ in range(15):
        if not clients():
            return
        time.sleep(.2)
    raise RuntimeError('Native wlan0 DHCP client did not stop')

def start_dhcp():
    if not clients():
        # Same native invocation observed on this firmware; do not affect eth0.
        # Starts as a background child; no dependency on SSH or Guppy.
        subprocess.Popen([DHCP, '-i', IFACE], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)

def addresses():
    lines = run('ip','-4','addr','show','dev',IFACE).stdout.splitlines()
    return [m.group(1) for line in lines for m in [re.search(r'\binet (\d+\.\d+\.\d+\.\d+/\d+)\b',line)] if m]

def routes():
    lines = run('ip','-4','route','show').stdout.splitlines()
    return [line.split() for line in lines if line.startswith('default ')]

def wifi_routes():
    return [r for r in routes() if 'dev' in r and r[r.index('dev')+1] == IFACE]

def wifi_dns():
    if not RESOLVER.is_file():
        return []
    r = []
    for line in RESOLVER.read_text(errors='replace').splitlines():
        m = re.fullmatch(r'\s*nameserver\s+(\S+)\s*#\s*wlan0\s*',line)
        if m:
            try:
                r.append(str(ipaddress.IPv4Address(m.group(1))))
            except ValueError:
                pass
    return r

def replace_wifi_dns(values):
    # Preserve Ethernet and untagged resolver lines; never replace /etc symlink.
    need(RESOLVER_LINK.resolve() == RESOLVER and RESOLVER.is_file()
         and not RESOLVER.is_symlink(), 'Unexpected resolver path; refuse DNS changes')
    st = RESOLVER.stat()
    old = RESOLVER.read_text(errors='strict')
    lines = old.splitlines(keepends=True)
    keep = ''.join(x for x in lines if not re.fullmatch(r'\s*nameserver\s+\S+\s*#\s*wlan0\s*',x))
    if keep and not keep.endswith('\n'):
        keep += '\n'
    keep += ''.join('nameserver %s # wlan0\n'%v for v in values if v)
    if keep != old:
        atomic(RESOLVER, keep.encode(), stat.S_IMODE(st.st_mode), (st.st_uid,st.st_gid))

def live():
    result = dict.fromkeys(LIVE_KEYS, '')
    a = addresses()
    if a:
        v = ipaddress.IPv4Interface(a[0]);result['ip']=str(v.ip);result['mask']=str(v.netmask)
    r = wifi_routes()
    if r and 'via' in r[0]:
        result['gateway']=r[0][r[0].index('via')+1]
    dns = wifi_dns()
    for k,v in zip(('dns1','dns2'),dns):
        result[k]=v
    return result

def probe(ip):
    if any(str(ipaddress.IPv4Interface(a).ip)==ip for a in addresses()):
        return
    # BusyBox/iputils DAD: exit zero means no duplicate reply.
    p = run('/sbin/arping','-D','-I',IFACE,'-c','2','-w','4',ip,timeout=6,check=False)
    need(p.returncode == 0, 'Address collision or ARP probe unavailable; choose another IP')

def remove_wifi_defaults():
    # Remove only defaults explicitly tied to wlan0. Ethernet stays untouched.
    for r in wifi_routes():
        cmd = ['ip','-4','route','del','default']
        if 'via' in r:
            cmd.extend(('via',r[r.index('via')+1]))
        cmd.extend(('dev',IFACE))
        if 'metric' in r:
            cmd.extend(('metric',r[r.index('metric')+1]))
        run(*cmd)

def apply_static(cfg, check_conflict=True):
    if check_conflict:
        probe(cfg['ip'])
    # Validate all critical local paths before stopping the native client.
    need(RESOLVER_LINK.resolve()==RESOLVER and RESOLVER.is_file()
         and not RESOLVER.is_symlink(), 'Unexpected resolver path')
    clients()
    put_json(OWNER,cfg)
    stop_dhcp()
    target = '%s/%s'%(cfg['ip'],prefix(cfg))
    # Add before deleting so a typo with the same subnet does not remove both.
    if target not in addresses():
        run('ip','-4','addr','add',target,'brd','+','dev',IFACE)
    for a in addresses():
        if a != target:
            run('ip','-4','addr','del',a,'dev',IFACE)
    remove_wifi_defaults()
    # Explicit metric avoids replacing a competing eth0 default route.
    run('ip','-4','route','add','default','via',cfg['gateway'],'dev',IFACE,'metric','600')
    replace_wifi_dns([cfg['dns1'],cfg['dns2']])
    need(verify_static(cfg), 'Static IP readback failed')
    # ARP the configured gateway to verify layer-2 reachability without an Internet dependency.
    need(run('/sbin/arping','-I',IFACE,'-c','2','-w','4',cfg['gateway'],timeout=6,check=False).returncode==0,
         'Configured gateway did not answer ARP; reverting')

def verify_static(cfg):
    a = addresses()
    target = '%s/%s'%(cfg['ip'],prefix(cfg))
    r = wifi_routes()
    return a == [target] and any('via' in x and x[x.index('via')+1]==cfg['gateway'] for x in r) and not clients() and wifi_dns()==[cfg[k] for k in ('dns1','dns2') if cfg[k]]

def apply_dhcp():
    # Native script owns DHCP. If our static transaction wrote the ownership
    # marker, clean up its WLAN settings and restart only the known client.
    # In the ordinary DHCP case, do not touch a valid native lease.
    if OWNER.exists():
        stop_dhcp()
        remove_wifi_defaults()
        for a in addresses():
            run('ip','-4','addr','del',a,'dev',IFACE)
        replace_wifi_dns([])
        start_dhcp()
        OWNER.unlink()
    elif not clients():
        start_dhcp()
    deadline=time.monotonic()+18
    while time.monotonic()<deadline:
        if clients() and addresses():
            return
        time.sleep(1)
    raise RuntimeError('Waiting for router DHCP lease; native DHCP requested')

def printer_idle():
    # Exact U6 idle check, no motion or G-code, no macro-pack prerequisite.
    spec=importlib.util.spec_from_file_location('guppy_idle',str(BASE/'wifi-check-idle.py'))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    mod.query(require_macros=False)

class Manager:
    def __init__(self):
        self.saved = read_json(PROFILE, dict(DEFAULT))
        if self.saved.get('mode') == 'static':
            self.saved = dict(normalize(self.saved), ssid=self.saved.get('ssid',''))
        else:
            self.saved = dict(DEFAULT)
        self.active=dict(DEFAULT)
        self.pending=None
        self.phase='idle'
        self.message='Waiting for native Wi-Fi connection.'
        self.req=''
        self.blocked=''
        self.stopping=False
        self.network=''
        self.associated_at=0
    def status(self, now=None):
        if now is None:
            now=time.monotonic()
        wlan=ssid()
        try:
            current=live()
            ready=bool(wlan and Path(WPA).exists() and not find_clients()[1])
        except Exception:
            current=dict.fromkeys(LIVE_KEYS,'')
            ready=False
        saved=self.saved if self.saved.get('ssid')==wlan else dict(DEFAULT)
        put_json(RUN/'status.json', {'stamp': now,'ssid': wlan,'live': current,
             'saved': saved,'mode': self.active['mode'],'phase': self.phase,
             'ready': ready,'message': self.message,'request': self.req,
             'remaining': max(0,int(self.pending['deadline']-now)) if self.pending else 0})
    def set_phase(self, phase, text):
        self.phase=phase;self.message=text;self.status()
    def target(self,cfg):
        if cfg['mode']=='static':
            apply_static(cfg)
        else:
            apply_dhcp()
        self.active=cfg
    def restore(self, reason):
        prior=self.pending['previous'] if self.pending else dict(DEFAULT)
        if prior.get('mode')=='static' and prior.get('ssid')!=ssid():
            prior=dict(DEFAULT)
        self.set_phase('working',reason+' Restoring previous setup.')
        try:
            self.target(prior)
            self.message=reason+' Previous settings restored.'
            if prior['mode']=='dhcp' and self.saved.get('ssid')==ssid():self.blocked=ssid()
            JOURNAL.unlink(missing_ok=True)
        except Exception as e:
            # If exact old static cannot be restored, try native DHCP.
            try:
                apply_dhcp()
                self.active=dict(DEFAULT)
                self.message=reason+' Previous static unavailable; native DHCP restored.'
                JOURNAL.unlink(missing_ok=True)
            except Exception as fallback:
                self.active=dict(DEFAULT)
                self.blocked=ssid()
                self.message='Recovery needs attention: '+str(fallback)
                # Retain journal; recovery can be retried by service restart.
        self.pending=None;self.phase='idle';self.status()
    def handle(self, r):
        self.req=str(r.get('id',''))[:100]
        action=r.get('action')
        if action=='test':
            need(self.pending is None,'Finish or revert the current test')
            current=ssid()
            need(current and current==r.get('ssid'),'Wi-Fi network changed; reopen the panel')
            printer_idle()
            cfg=normalize(r)
            if cfg['mode']=='static':
                cfg['ssid']=current
                # Empty DNS fields retain current native values, if available.
                current_dns=wifi_dns()
                for i,k in enumerate(('dns1','dns2')):
                    if not cfg[k] and i<len(current_dns):cfg[k]=current_dns[i]
                # Probe before writing journal or altering native DHCP.
                probe(cfg['ip'])
            self.pending={'previous':self.active.copy(),'target':cfg,'ssid':current,
                          'deadline':time.monotonic()+TEST_SECONDS}
            put_json(JOURNAL, self.pending)
            self.set_phase('working','Applying temporary settings. Wi-Fi may disconnect.')
            try:
                self.target(cfg)
                self.pending['deadline']=time.monotonic()+TEST_SECONDS
                self.set_phase('test','Test active: verify the new connection.')
            except Exception as e:
                self.restore('Test failed: '+str(e))
        elif action in ('keep','undo'):
            need(self.pending is not None and self.phase=='test','No active Wi-Fi test')
            if action=='undo':
                self.restore('Test canceled.')
            else:
                need(ssid()==self.pending['ssid'],'Wi-Fi network changed; revert')
                cfg=self.pending['target']
                need(verify_static(cfg) if cfg['mode']=='static' else bool(clients() and addresses()),'Network readback unavailable; do not save')
                # Commit first; a power cut before this leaves old persisted profile.
                put_json(PROFILE,cfg)
                self.saved=cfg;self.active=cfg;self.pending=None;self.blocked=''
                JOURNAL.unlink(missing_ok=True);self.phase='idle';self.message='Saved permanently.'
        elif action=='recover':
            # Used only by local installer rollback. Test first, then confirm.
            if self.pending:
                self.restore('Test reverted.')
            self.set_phase('working','Returning to native DHCP.')
            apply_dhcp()
            self.active=self.saved=dict(DEFAULT);put_json(PROFILE,self.saved)
            JOURNAL.unlink(missing_ok=True);self.phase='idle';self.message='Native DHCP restored.'
        else:
            raise RuntimeError('Unknown network request')
        self.status()
    def periodic(self):
        current=ssid()
        if self.pending:
            if current!=self.pending['ssid'] or time.monotonic()>=self.pending['deadline']:
                self.restore('Wi-Fi changed or test expired.')
            elif self.phase=='test' and self.active['mode']=='static' and not verify_static(self.active):
                self.restore('Native network settings changed during test.')
            return
        if not current:
            self.network=''
            return
        if self.active.get('mode')=='static' and self.active.get('ssid')!=current:
            self.set_phase('working','Network changed; returning to native DHCP.')
            apply_dhcp();self.active=dict(DEFAULT);self.phase='idle'
        # After association, native startup must have produced its own WLAN lease.
        if current!=self.network:
            self.network=current;self.blocked='';self.associated_at=time.monotonic()
            # A genuine association/reconnect may restart the native client.
            # Allow one reapplication on the saved SSID, not an endless fight.
            if self.active.get('mode')=='static' and self.active.get('ssid')==current and not verify_static(self.active):
                self.active=dict(DEFAULT)
        if self.saved.get('mode')=='static' and self.saved.get('ssid')==current and current!=self.blocked:
            if self.active!=self.saved or not verify_static(self.saved):
                # No repeated fight with unexpected native DHCP respawn. On
                # a normal boot wait for the native association and lease.
                if self.active==self.saved:
                    self.blocked=current
                    self.set_phase('working','Native networking took control; restoring DHCP.')
                    apply_dhcp();self.active=dict(DEFAULT);self.phase='idle'
                    self.message='Static profile retained, native DHCP active. Retest on this network.'
                elif (clients() and addresses()) or time.monotonic()-self.associated_at>=15:
                    self.set_phase('working','Applying saved static IP to this Wi-Fi.')
                    try:
                        self.target(self.saved)
                        self.message='Saved static IP active.'
                    except Exception as e:
                        self.blocked=current
                        try:
                            apply_dhcp()
                        finally:
                            self.active=dict(DEFAULT);self.message='Saved static failed; using native DHCP: '+str(e)
                    self.phase='idle'
        elif self.active['mode']=='dhcp' and self.phase=='idle' and self.message.startswith('Waiting'):
            if addresses():
                self.message='DHCP active. Test settings to change Wi-Fi address.'
    def loop(self):
        # An interrupted in-boot transaction must roll back before accepting new input.
        j=read_json(JOURNAL)
        if not j and OWNER.exists():
            # A confirmed static profile can survive manager restarts within
            # the same boot. If it no longer matches, return to native DHCP.
            if self.saved.get('mode')=='static' and self.saved.get('ssid')==ssid() and verify_static(self.saved):
                self.active=self.saved
            else:
                try:
                    apply_dhcp()
                except Exception as e:
                    self.message='Native DHCP recovery: '+str(e)
        if j:
            self.pending=j
            if j.get('target')==self.saved:
                # Committed before crash. Recover confirmed profile, not old test.
                self.pending=None
                JOURNAL.unlink(missing_ok=True)
                if self.saved['mode']=='static' and self.saved.get('ssid')==ssid():
                    if verify_static(self.saved):self.active=self.saved
                    else:self.target(self.saved)
                else:apply_dhcp()
            else:
                self.restore('Interrupted test.')
        while not self.stopping and (BASE/'wifi-network.enabled').exists() and not (BASE/'wifi-network.disabled').exists():
            try:
                req=RUN/'request.json'
                if req.exists():
                    r=read_json(req);req.unlink()
                    try:
                        self.handle(r)
                    except Exception as e:
                        self.message=str(e)
                        if not self.pending:
                            self.phase='idle'
                self.periodic()
            except Exception as e:
                self.message='Network manager: '+str(e)
                if not self.pending:
                    self.phase='idle'
            self.status()
            time.sleep(2)
        if self.pending:
            self.restore('Service stopped.')

def main():
    need(os.geteuid()==0,'Run as root')
    RUN.mkdir(mode=0o700,exist_ok=True)
    need(not RUN.is_symlink() and RUN.is_dir() and RUN.stat().st_uid==0 and
         stat.S_IMODE(RUN.stat().st_mode)==0o700,'Unsafe local runtime directory')
    if len(sys.argv)>1 and sys.argv[1] in ('status','restore-check','service-check'):
        p=read_json(PROFILE,dict(DEFAULT));j=read_json(RUN/'status.json',{})
        fresh=bool(j) and 0<=time.monotonic()-j.get('stamp',-1000)<12
        print('Saved mode:',p.get('mode'),'Service:', 'running' if fresh else 'unavailable')
        if fresh:
            print('Active:',j.get('mode'),'Phase:',j.get('phase'),'IP:',j.get('live',{}).get('ip'),'Message:',j.get('message'))
        if sys.argv[1]=='service-check':
            need(fresh and j.get('phase')=='idle' and j.get('ready'), 'Wi-Fi manager not ready')
        if sys.argv[1]=='restore-check':
            need(p.get('mode')=='dhcp' and not OWNER.exists() and not JOURNAL.exists()
                 and bool(clients()) and bool(addresses()),
                 'First switch to DHCP on the IP page, test, and Keep. Do not remove a live static configuration.')
        return
    if len(sys.argv)>1 and sys.argv[1]=='check':
        need(Path(WPA).exists() and bool(ssid()),'Wi-Fi must be associated for installation')
        need(len(clients())==1,'Expected one native udhcpc -i wlan0 process')
        need(RESOLVER_LINK.resolve()==RESOLVER and RESOLVER.is_file() and not RESOLVER.is_symlink(),'Expected native resolver path')
        need(os.access('/sbin/arping',os.X_OK) and os.access(DHCP,os.X_OK),'Native arping/udhcpc missing')
        need(bool(live()['ip']) and bool(live()['gateway']),'Expected native Wi-Fi lease and gateway')
        print('PASS: native WLAN DHCP, resolver and associated Wi-Fi verified; no network changes.')
        return
    with (RUN/'lock').open('a') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return
        m=Manager()
        signal.signal(signal.SIGTERM,lambda *_:setattr(m,'stopping',True))
        signal.signal(signal.SIGINT,lambda *_:setattr(m,'stopping',True))
        m.loop()

if __name__=='__main__':
    main()
