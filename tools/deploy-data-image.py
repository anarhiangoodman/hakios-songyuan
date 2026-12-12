#!/usr/bin/env python3
"""Initialize only the backed-up, empty 16 GiB unixnu tail; never overwrite existing Data."""
import argparse,hashlib,importlib.util,json,os,select,struct,subprocess,time
from pathlib import Path
from transport import Device
SIZE=16<<30
def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
 return h.hexdigest()
def tail_hash(serial):
 p=subprocess.Popen(['adb','-s',serial,'exec-out','su','-c','dd if=/dev/block/by-name/unixnu bs=1048576 skip=16384 count=16384 2>/dev/null'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
 h=hashlib.sha256();n=0;deadline=time.monotonic()+600
 try:
  while True:
   left=deadline-time.monotonic()
   if left<=0 or not select.select([p.stdout],[],[],min(left,30))[0]:raise TimeoutError('tail read timed out')
   b=os.read(p.stdout.fileno(),1<<20)
   if not b:break
   n+=len(b)
   if n>SIZE:raise ValueError('oversized tail')
   h.update(b)
  if p.wait(timeout=10) or n!=SIZE:raise ValueError('short or failed tail read')
  return h.hexdigest()
 finally:
  if p.poll() is None:p.kill();p.wait()
def deploy(a):
 if not a.initialize_empty_tail:raise ValueError('explicit initialization flag required')
 backup=json.loads(a.backup.with_name('tail-backup.json').read_text())
 if backup.get('nonzero_bytes')!=0 or backup.get('root_unchanged') is not True or a.backup.stat().st_size!=SIZE or digest(a.backup)!=backup['sha256']:raise ValueError('requires verified full empty-tail backup')
 if a.image.stat().st_size!=SIZE:raise ValueError('wrong Data image capacity')
 with a.image.open('rb') as f:header=f.read(4096)
 if header[32:36]!=b'NXSB' or struct.unpack_from('<IQ',header,36)!=(4096,4194304):raise ValueError('wrong APFS geometry')
 subprocess.run([str(a.checker),str(a.image)],check=True,timeout=120)
 writable=subprocess.check_output([str(a.reader),'writable',str(a.image)],text=True,timeout=120)
 if 'writable in place' not in writable:raise ValueError('image is not writable')
 want=digest(a.image);d=Device(a.report.parent)
 spec=importlib.util.spec_from_file_location('root',Path(__file__).with_name('inspect-root.py'));root=importlib.util.module_from_spec(spec);spec.loader.exec_module(root)
 before=root.inspect(d)
 if before['image_bytes']>SIZE:raise ValueError('root image overlaps Data')
 serial=os.environ['ANDROID_SERIAL']
 if tail_hash(serial)!=backup['sha256']:raise ValueError('tail changed since backup; refusing overwrite')
 result={'offset':SIZE,'bytes':SIZE,'sha256':want,'root_before':before,'write_started':True,'verified':False}
 a.report.write_text(json.dumps(result,indent=2)+'\n')
 with a.image.open('rb') as f:
  subprocess.run(['adb','-s',serial,'exec-out','su','-c','dd of=/dev/block/by-name/unixnu bs=1048576 seek=16384 count=17179869184 iflag=count_bytes conv=notrunc,fsync && sync'],stdin=f,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=600)
 result['readback_sha256']=tail_hash(serial)
 result['root_unchanged']=root.inspect(d)==before
 result['verified']=result['readback_sha256']==want and result['root_unchanged']
 a.report.write_text(json.dumps(result,indent=2)+'\n')
 if not result['verified']:raise ValueError('Data readback or root verification failed; stop device writes')
 print('Data tail initialized and fully verified; original root unchanged')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['image','backup','checker','reader','report']:p.add_argument('--'+n,type=Path,required=True)
 p.add_argument('--initialize-empty-tail',action='store_true')
 deploy(p.parse_args())
