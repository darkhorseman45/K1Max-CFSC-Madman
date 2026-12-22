#!/usr/bin/env python3
"""Local-only Guppy screen mirror. No G-code endpoint and no Linux input writes."""
import argparse
import hmac
import json
import mmap
import os
import pathlib
import secrets
import socket
import struct
import threading
import time
import zlib
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn

WIDTH, HEIGHT = 800, 480
SIZE = WIDTH * HEIGHT * 4
SOCKET = '/tmp/guppy-cfsc-remote/control.sock'
ROOT = pathlib.Path(__file__).resolve().parent

def chunk(kind, body):
    return struct.pack('!I', len(body)) + kind + body + struct.pack('!I', zlib.crc32(kind + body) & 0xffffffff)

def png_bgra(data):
    if len(data) != SIZE:
        raise ValueError('Wrong framebuffer size')
    pixels = bytearray(WIDTH * HEIGHT * 3)
    pixels[0::3] = data[2::4]
    pixels[1::3] = data[1::4]
    pixels[2::3] = data[0::4]
    row = WIDTH * 3
    raw = b''.join(b'\0' + pixels[i:i+row] for i in range(0, len(pixels), row))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!IIBBBBB', WIDTH, HEIGHT, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 1)) + chunk(b'IEND', b''))

def key_load():
    path = ROOT / 'remote-control.key'
    if not path.exists():
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as f:
            f.write(secrets.token_hex(16) + '\n')
    os.chmod(str(path), 0o600)
    key = path.read_text().strip()
    if len(key) != 32 or any(c not in '0123456789abcdef' for c in key):
        raise ValueError('Invalid remote-control.key')
    return key

def active_guppy():
    try:
        with open(str(ROOT / 'guppy.pid')) as f:
            pid = f.read().strip()
        if not pid.isdigit():
            return False
        return os.readlink('/proc/' + pid + '/exe') == str(ROOT / 'guppyscreen')
    except OSError:
        return False

class Mirror:
    def __init__(self):
        self.key = key_load()
        self.lock = threading.Lock()
        self.inputs = threading.Lock()
        self.frame = None
        self.when = 0
        self.client = None
        self.last_input = 0
        self.pressed = False
        self.x = self.y = 0
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.sock.settimeout(.2)

    def get_frame(self):
        if not active_guppy():
            raise RuntimeError('Sick Fish Barracuda is not running')
        with self.lock:
            now = time.monotonic()
            if self.frame is not None and now - self.when < .32:
                return self.frame
            with open('/dev/fb1', 'rb', buffering=0) as f:
                with mmap.mmap(f.fileno(), SIZE, access=mmap.ACCESS_READ) as m:
                    data = m[:]
            self.frame = png_bgra(data)
            self.when = now
            return self.frame

    def send(self, x, y, action):
        if not active_guppy():
            raise RuntimeError('Sick Fish Barracuda is not running')
        self.sock.sendto(struct.pack('!4sHHB', b'GPR1', x, y, action), SOCKET)

    def pointer(self, params):
        if not isinstance(params, dict):
            raise ValueError('Invalid input')
        x, y, action, client = (params.get(k) for k in ('x','y','action','client'))
        if type(x) is not int or type(y) is not int or not (0 <= x < WIDTH and 0 <= y < HEIGHT):
            raise ValueError('Invalid coordinates')
        if action not in ('down','move','up','cancel') or not isinstance(client, str) or len(client) != 32 or any(c not in '0123456789abcdef' for c in client):
            raise ValueError('Invalid pointer request')
        with self.inputs:
            now = time.monotonic()
            # One controller at a time; an expired contact is canceled, never released as a click.
            if self.pressed and now-self.last_input > .9:
                try:
                    self.send(self.x, self.y, 4)
                except OSError:
                    pass
                self.pressed = False
                self.client = None
            if self.pressed and self.client != client:
                raise PermissionError('Another browser is controlling the screen')
            if action == 'down':
                if self.pressed:
                    raise ValueError('Pointer already pressed')
                self.send(x, y, 1)
                self.client, self.pressed = client, True
            elif action == 'move':
                if not self.pressed:
                    return
                self.send(x, y, 2)
            elif action == 'up':
                if not self.pressed:
                    return
                self.send(x, y, 3)
                self.client, self.pressed = None, False
            else:
                if not self.pressed:
                    return
                self.send(x, y, 4)
                self.client, self.pressed = None, False
            self.x, self.y, self.last_input = x, y, now

class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'
    server_version = 'GuppyMirror'
    def log_message(self, *args):
        pass

    def respond(self, code, mime, body):
        self.send_response(code)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'SAMEORIGIN')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' blob:; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'self'; object-src 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def error(self, code, msg):
        return self.respond(code, 'application/json', json.dumps({'error': msg}).encode())

    def authorize(self):
        key = self.headers.get('X-Guppy-Key', '')
        if len(key) != 32 or not hmac.compare_digest(key, self.server.mirror.key):
            self.error(401, 'Enter the Sick Fish Barracuda access code')
            return False
        # No CORS support. Require same-origin browser requests when that signal is available.
        if self.headers.get('Sec-Fetch-Site') == 'cross-site':
            self.error(403, 'Cross-site remote control is refused')
            return False
        return True

    def do_GET(self):
        paths = {'/':'mirror.html', '/mirror.js':'mirror.js', '/mirror.css':'mirror.css'}
        if self.path in paths:
            name = paths[self.path]
            kind = {'mirror.html':'text/html; charset=utf-8', 'mirror.js':'text/javascript; charset=utf-8', 'mirror.css':'text/css; charset=utf-8'}[name]
            return self.respond(200, kind, (ROOT / name).read_bytes())
        if self.path != '/frame.png':
            return self.error(404,'Not found')
        if not self.authorize():
            return
        try:
            return self.respond(200,'image/png', self.server.mirror.get_frame())
        except (OSError, RuntimeError, ValueError):
            return self.error(503,'Sick Fish Barracuda display not available')

    def do_POST(self):
        if self.path != '/pointer':
            return self.error(404,'Not found')
        if not self.authorize():
            return
        try:
            if self.headers.get('Content-Type','').split(';')[0] != 'application/json':
                return self.error(415,'JSON required')
            size = int(self.headers.get('Content-Length',0))
            if not 0 < size <= 512:
                return self.error(400,'Invalid request length')
            params = json.loads(self.rfile.read(size).decode())
            self.server.mirror.pointer(params)
            return self.respond(200,'application/json',b'{"accepted":true}')
        except PermissionError as exc:
            return self.error(409,str(exc))
        except (ValueError, TypeError):
            return self.error(400,'Invalid pointer event')
        except (OSError, RuntimeError):
            return self.error(503,'Sick Fish Barracuda input not available')

class Server(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    # Keep requests bounded for the printer CPU and memory.
    request_queue_size = 8
    slots = threading.BoundedSemaphore(6)
    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise
    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()
    def get_request(self):
        request, addr = super().get_request()
        request.settimeout(3)
        return request, addr

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=7137)
    args = parser.parse_args()
    server = Server(('127.0.0.1', args.port), Handler)
    server.mirror = Mirror()
    print('Guppy mirror listening on loopback port', args.port, flush=True)
    server.serve_forever(poll_interval=.5)
if __name__ == '__main__':
    main()
