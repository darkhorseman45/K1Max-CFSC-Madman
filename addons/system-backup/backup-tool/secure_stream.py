"""Versioned authenticated streaming format for Alliance Backup trial.
Uses AES-256-GCM from cryptography, full 16-byte tags, distinct per-member
keys, and monotonically increasing frame nonces. Not a 7-Zip file.
"""
import hashlib
import hmac
import io
import os
import struct

MAGIC=b'ABK1'
FRAME=256*1024
ITERATIONS=600000

def new_salt():
    return os.urandom(16)

def master_key(password,salt,iterations=ITERATIONS):
    if len(salt)!=16 or iterations!=ITERATIONS:
        raise ValueError('Unsupported key derivation parameters')
    return hashlib.pbkdf2_hmac('sha256',password.encode('utf-8'),salt,iterations,dklen=32)

def subkey(master,name):
    return hmac.new(master,b'Alliance Backup member v1\0'+name.encode('ascii'),hashlib.sha256).digest()

def manifest_mac(master,data):
    return hmac.new(master,b'Alliance Backup manifest v1\0'+data,hashlib.sha256).hexdigest()

class EncryptWriter:
    def __init__(self,out,key,name):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        self.out=out;self.aead=AESGCM(subkey(key,name));self.index=0
        self.header=MAGIC+os.urandom(8);self.name=name.encode('ascii')
        self.buffer=bytearray();self.closed=False;out.write(self.header)
    def _frame(self,b):
        if self.index>=2**32:raise ValueError('Backup member too large')
        count=struct.pack('>I',self.index);n=struct.pack('>I',len(b))
        aad=self.header+self.name+b'\0'+count+n
        self.out.write(n+self.aead.encrypt(self.header[4:]+count,bytes(b),aad))
        self.index+=1
    def write(self,b):
        if self.closed:raise ValueError('Stream closed')
        v=memoryview(b)
        while len(v):
            n=min(FRAME-len(self.buffer),len(v))
            self.buffer.extend(v[:n]);v=v[n:]
            if len(self.buffer)==FRAME:
                self._frame(self.buffer);self.buffer.clear()
        return len(b)
    def flush(self):
        self.out.flush()
    def close(self):
        if self.closed:return
        if self.buffer:self._frame(self.buffer);self.buffer.clear()
        self._frame(b'');self.closed=True
        self.out.flush()

class DecryptReader(io.RawIOBase):
    def __init__(self,source,key,name):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        self.source=source;self.aead=AESGCM(subkey(key,name));self.index=0
        self.header=self._exact(12);self.name=name.encode('ascii')
        if self.header[:4]!=MAGIC:raise ValueError('Invalid encrypted backup header')
        self.pending=memoryview(b'');self.finished=False
    def readable(self):return True
    def _exact(self,n):
        b=self.source.read(n)
        if len(b)!=n:raise ValueError('Truncated encrypted backup')
        return b
    def _next(self):
        n=self._exact(4);length=struct.unpack('>I',n)[0]
        if length>FRAME or self.index>=2**32:raise ValueError('Invalid encrypted frame')
        count=struct.pack('>I',self.index)
        data=self.aead.decrypt(self.header[4:]+count,self._exact(length+16),self.header+self.name+b'\0'+count+n)
        self.index+=1
        if length==0:
            if self.source.read(1):raise ValueError('Unexpected bytes after encrypted end marker')
            self.finished=True
        return memoryview(data)
    def readinto(self,b):
        if self.finished:return 0
        if not self.pending:self.pending=self._next()
        n=min(len(b),len(self.pending))
        b[:n]=self.pending[:n];self.pending=self.pending[n:]
        return n
