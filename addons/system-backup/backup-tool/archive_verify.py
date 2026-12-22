import gzip
import hashlib
import io
from pathlib import Path
import secure_stream as secure
CHUNK=256*1024
def require(condition,message):
    if not condition:raise RuntimeError(message)

class SplitReader(io.RawIOBase):
    def __init__(self, folder, segments):
        self.folder,self.segments=Path(folder),iter(segments);self.file=None
    def readable(self):return True
    def readinto(self,b):
        while True:
            if self.file is None:
                seg=next(self.segments,None)
                if seg is None:return 0
                self.file=(self.folder/seg['file']).open('rb')
            n=self.file.readinto(b)
            if n:return n
            self.file.close();self.file=None
    def close(self):
        if self.file:self.file.close()
        super().close()

def verify_member(folder, member, check=lambda:None, key=None, output=None):
    for seg in member['segments']:
        sha=hashlib.sha256(); count=0
        with (Path(folder)/seg['file']).open('rb') as f:
            while True:
                data=f.read(CHUNK)
                if not data:break
                sha.update(data);count+=len(data);check()
        require(count==seg['size'] and sha.hexdigest()==seg['sha256'],'Segment verification failed: '+seg['file'])
    sha=hashlib.sha256();total=0
    with io.BufferedReader(SplitReader(folder,member['segments'])) as source:
        stream=io.BufferedReader(secure.DecryptReader(source,key,member['name'])) if key is not None else source
        try:
            with gzip.GzipFile(fileobj=stream,mode='rb') as f:
                while True:
                    data=f.read(CHUNK)
                    if not data:break
                    sha.update(data);total+=len(data);check()
                    require(total<=member['size'],'Unexpected decompressed size')
                    if output is not None:output.write(data)
            # Ensure authenticated end record and no appended data.
            require(not stream.read(1),'Trailing bytes in compressed stream')
        finally:
            if stream is not source:stream.close()
    require(total==member['size'] and sha.hexdigest()==member['sha256'],'Decompressed stream verification failed')

