"""Build compact, checksum-bound COPY/LITERAL update from existing U17 to English U17."""
import sys,struct,zlib,base64
from pathlib import Path
base,new,out=map(Path,sys.argv[1:])
a=base.read_bytes(); b=new.read_bytes(); n=len(b)
k=32
idx={}
for i in range(0,len(a)-k+1,k):
    key=a[i:i+k]
    if key not in idx:idx[key]=i
ops=bytearray(); lit=bytearray()
def flush():
    if lit:
        ops.extend(b'L'+struct.pack('<I',len(lit))+lit);lit.clear()
i=0
while i<n:
    j=idx.get(b[i:i+k],-1)
    if j>=0:
        length=k
        limit=min(len(a)-j,n-i)
        while length+4096<=limit and a[j+length:j+length+4096]==b[i+length:i+length+4096]:length+=4096
        while length+64<=limit and a[j+length:j+length+64]==b[i+length:i+length+64]:length+=64
        while length<limit and a[j+length]==b[i+length]:length+=1
        flush();ops.extend(b'C'+struct.pack('<II',j,length));i+=length
    else:lit.append(b[i]);i+=1
flush();ops.extend(b'E')
compressed=zlib.compress(ops,9)
out.mkdir(exist_ok=True)
for i in range(0,len(compressed),60000):
    (out/('delta-%03d.b64'%(i//60000))).write_bytes(base64.encodebytes(compressed[i:i+60000]))
print(len(ops),len(compressed),len(list(out.glob('*.b64'))))
