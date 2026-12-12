#!/usr/bin/env python3
"""Build and check an empty 16 GiB APFS Data candidate; never access a device."""
import argparse,json,subprocess,tempfile
from pathlib import Path
SIZE=16<<30
OFFSET=16<<30
def build(userland,checker,reader,out):
 if out.exists():raise ValueError('output must not exist')
 out.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory() as d:
  subprocess.run(['python3',userland/'tools/apfs/mkapfs.py','--blocks',str(SIZE//4096),'-o',out,'Data='+d+',role=data'],check=True)
 if out.stat().st_size!=SIZE:raise ValueError('unexpected image capacity')
 subprocess.run([checker,out],check=True)
 result=subprocess.check_output([reader,'writable',out],text=True)
 if 'writable in place' not in result:raise ValueError('not writable')
 report={'device_access':False,'written_to_device':False,'candidate_offset':OFFSET,'bytes':SIZE,'partition_bytes':32<<30,'gpt_changes':False,'existing_root_rewritten':False,'tail_backup_required':True,'writable_check':result}
 out.with_suffix('.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['userland','checker','reader','out']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();build(a.userland,a.checker,a.reader,a.out)
