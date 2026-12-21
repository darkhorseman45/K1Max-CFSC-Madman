"""Local synthetic-camera tests; no printer access."""
from pathlib import Path
import http.client
import importlib.util
import json
import socket
import subprocess
import sys
import tempfile
import threading
import time
from urllib.request import urlopen

P=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('camera',P/'camera-server-v2.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def wait_for(fn,timeout=7):
    end=time.monotonic()+timeout
    while not fn():
        if time.monotonic()>=end:raise AssertionError('Timed out')
        time.sleep(.05)
with tempfile.TemporaryDirectory() as d:
    t=Path(d);fake=t/'fake.py'
    fake.write_text('import os,time\nwhile True:\n os.write(1,b"--ffmpeg\\r\\nContent-type: image/jpeg\\r\\n\\r\\n"+b"\\xff\\xd8"+b"x"*8192+b"\\xff\\xd9")\n time.sleep(.05)\n')
    cap=m.Capture([sys.executable,'-u',str(fake)],str(t/'log'),idle=.4)
    server=m.Server(('127.0.0.1',0),cap)
    port=server.server_address[1]
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base='http://127.0.0.1:%d'%port
    def status():
        with urlopen(base+'/status',timeout=3) as f:return json.load(f)
    try:
        assert status()['starts']==0 and not status()['capture_running']
        print('PASS: boot and status do not start FFmpeg')
        with urlopen(base+'/snapshot',timeout=3) as f:
            assert f.headers['Content-Type']=='image/jpeg'
            assert f.read()==b'\xff\xd8'+b'x'*8192+b'\xff\xd9'
        assert status()['capture_running'] and status()['starts']==1
        with urlopen(base+'/?action=snapshot',timeout=3) as f:assert f.read().startswith(b'\xff\xd8')
        assert status()['starts']==1
        wait_for(lambda:not status()['capture_running'])
        print('PASS: snapshot and legacy snapshot share capture; idle stops FFmpeg')
        c1=http.client.HTTPConnection('127.0.0.1',port,timeout=4)
        c2=http.client.HTTPConnection('127.0.0.1',port,timeout=4)
        c1.request('GET','/stream');r1=c1.getresponse()
        c2.request('GET','/?action=stream');r2=c2.getresponse()
        assert r1.status==r2.status==200
        assert b'boundary=frame' in r1.headers['Content-Type'].encode()
        assert b'\xff\xd8' in r1.read(1000)
        assert b'\xff\xd8' in r2.read(1000)
        assert status()['clients']==2 and status()['starts']==2
        c1.sock.shutdown(socket.SHUT_RDWR) if c1.sock else None
        r1.close();c1.close()
        wait_for(lambda:status()['clients']==1)
        assert status()['capture_running']
        r2.close();c2.close()
        wait_for(lambda:status()['clients']==0)
        wait_for(lambda:not status()['capture_running'])
        assert status()['starts']==status()['stops']==2
        print('PASS: simultaneous stream viewers use one FFmpeg; last disconnect releases capture')
        with urlopen(base+'/snapshot',timeout=4) as f:assert f.read().endswith(b'\xff\xd9')
        assert status()['starts']==3
        pid=status()['ffmpeg_pid']
        cap.close()
        assert not cap.status()['capture_running']
        try:
            import os
            os.kill(pid,0)
        except ProcessLookupError:pass
        else:raise AssertionError('capture process survived shutdown')
        print('PASS: capture wakes again and server shutdown reaps child')
    finally:
        server.shutdown();server.server_close();cap.close()
