#!/usr/bin/env python3
"""Copy a verified RAM helper and add explicit read-only/gesture diagnostics."""
import argparse, hashlib, json, shutil, subprocess
from pathlib import Path

def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1<<20),b''):h.update(block)
 return h.hexdigest()

def build(source,userland,out):
 m=json.loads((source/'manifest.json').read_text())
 if out.exists() or m['persistent_data'] or m['root_rewritten']:raise ValueError('new RAM-only output required')
 for name in ['boot.apfs','helper.apfs']:
  if digest(source/name)!=m['artifacts'][name]['sha256']:raise ValueError('source hash mismatch')
 binaries={name:userland/'userland/obj'/name for name in ['lsprobe','anntouch']}
 for binary in binaries.values():
  if subprocess.check_output(['lipo','-archs',str(binary)],text=True).strip()!='arm64e':raise ValueError('requires compiled arm64e diagnostic')
  subprocess.run(['codesign','--verify',str(binary)],check=True)
 out.mkdir(parents=True);shutil.copy2(source/'boot.apfs',out/'boot.apfs');shutil.copytree(source/'helper',out/'helper')
 m['display_diagnostics']={}
 for name,binary in binaries.items():
  target=out/'helper/bin'/name;shutil.copy2(binary,target)
  m['display_diagnostics']['bin/'+name]=digest(target)
 # No rc/jobs changes: diagnostics and synthetic gestures run only on explicit request.
 subprocess.run(['python3',str(userland/'tools/apfs/mkapfs.py'),'-z','--plain','fw','-o',str(out/'helper.apfs'),'Songyuan='+str(out/'helper')],check=True)
 image=out/'helper.apfs'
 if image.stat().st_size>32<<20:raise ValueError('helper exceeds RAM budget')
 m['artifacts']['helper.apfs']={'bytes':image.stat().st_size,'sha256':digest(image)}
 (out/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['source','userland','out']:p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();build(a.source.resolve(),a.userland.resolve(),a.out.resolve())
