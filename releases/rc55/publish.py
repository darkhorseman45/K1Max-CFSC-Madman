#!/usr/bin/env python3
"""Reconstitute only the exact approved asset bytes; never rebuild firmware."""
import hashlib, pathlib, subprocess, sys, zipfile
P=pathlib.Path
base,out=map(P,sys.argv[1:]); out.mkdir(exist_ok=True)
assets=out/'assets';assets.mkdir(exist_ok=True)
patches=P(__file__).resolve().parent/'patches'
rows=[
 ('manual','Alliance-K1Max-CFSC-Release-RC5.4.zip','6630543ab6a2c38b36b2e2264569725899bdf619c3602d691731dd32e650109a','Alliance-K1Max-CFSC-Release-RC5.5.zip','3968e6893644227c2159e28ddd408346dcab0124c54196e337d7304bdfee45fa','1a2add0a1d3e936521e7602bf93ef15d26cf9a8abd6bab54dcac5e9f59ad8227'),
 ('kit','Alliance-Barracuda-USB-Installer-Development-R5.zip','b8099dd8429e63c622a69eb561b0ce66aa309b5f60e8ad831cc5fc07b41906da','Alliance-Barracuda-USB-Installer-Development-R6.zip','2f00fff5c0a67c3f409bce0c62462700fc658167fbd3c9989ffaa0742665cd8c','b9faf21cea0a4ba0c338cc056ced1508e4c3c151b46e25cf2b225db46822e40a'),
 ('image','CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img','3a966d56fa4a51f0ee4512a85943a2b028820cf74a95f42ed229187221c8277a','CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img','40976bb1db4332fc2b31e34340c252b40cfeef010b72f8e893f93effe16e1349','895ad1be5ba23926ec26236ac8f883e9559d3dd4cbd441afc0544383f20cdf87')]
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
for key,old,oldsha,new,newsha,deltasha in rows:
 assert digest(base/old)==oldsha,old
 parts=sorted(patches.glob(key+'-*.part'));assert len(parts)==6,key
 delta=out/(key+'.zst')
 with delta.open('wb') as f:
  for p in parts:f.write(p.read_bytes())
 assert digest(delta)==deltasha,key
 subprocess.check_call(['zstd','-q','-d','--long=28','--patch-from='+str(base/old),str(delta),'-o',str(assets/new)])
 assert digest(assets/new)==newsha,new
 (assets/(new+'.sha256')).write_text(newsha+'  '+new+'\n')
 print('PASS:',new,newsha)
img=assets/rows[2][3]
assert img.stat().st_size==224167016
with img.open('rb') as f:
 for offset,length,sha in [(1660,708012,'8c2a5b7fba2d3d29bd5092ee24ec8fa20af812126a9d951634f29508bae8de90'),(709672,7471168,'f2221c694cfb40973f1e92e00c9e745673de9a08243f7610e6f4f1bbc6f2eb96'),(8180840,215986176,'b09d69e6ae54cd9b59636cea7facab4bd30c4301fd8f5b4325ee9dda1dd5c957')]:
  f.seek(offset);data=f.read(length)
  assert len(data)==length and hashlib.sha256(data).hexdigest()==sha,offset
  if offset==8180840:(out/'rootfs.squashfs').write_bytes(data)
with zipfile.ZipFile(assets/rows[0][3]) as z:
 assert z.testzip() is None
 root='Alliance-K1Max-CFSC-Release-RC5/'
 for n,h in [('payload/backend/cfsc_calibration.py','987fa2e3c499c759f522dc5abca001196437f47714cbeb6fe4b84b5a0f6021c2'),('addons/sick-fish-brand/guppyscreen','cbbf215ee60c4028aa28601e9e4fe7f6c97c0579e9ac556c414893ff93da1017'),('addons/sick-fish-brand/update-center.py','4595d6fd66dfeed8a7c4480c9e73afb4ef7a4629106e5a8123f88f8c42b77ea9')]:
  assert hashlib.sha256(z.read(root+n)).hexdigest()==h,n
with zipfile.ZipFile(assets/rows[1][3]) as z:
 assert z.testzip() is None
 data=z.read('Alliance-USB-Installer-Development-R5/release.zip')
 assert hashlib.sha256(data).hexdigest()=='9f0f6a132783b55fdcac79ec2483992911addf3390ce7f47b4fa4ad905cce498'
 (out/'embedded-release.zip').write_bytes(data)
print('PASS: native RTOS/kernel, embedded payload and approved component fingerprints')
