#!/usr/bin/env python3
"""Copy a verified RAM helper and add explicit read-only/gesture diagnostics."""
import argparse, hashlib, json, shutil, subprocess
from pathlib import Path

def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1<<20),b''):h.update(block)
 return h.hexdigest()

def build(source,userland,out,poster_library=False,poster_metal=False):
 m=json.loads((source/'manifest.json').read_text())
 if out.exists() or m['persistent_data'] or m['root_rewritten']:raise ValueError('new RAM-only output required')
 if poster_metal and not m.get('metal'):raise ValueError('poster Metal requires a Metal helper')
 for name in ['boot.apfs','helper.apfs']:
  if digest(source/name)!=m['artifacts'][name]['sha256']:raise ValueError('source hash mismatch')
 binaries={name:userland/'userland/obj'/name for name in ['lsprobe','anntouch']}
 for binary in binaries.values():
  if subprocess.check_output(['lipo','-archs',str(binary)],text=True).strip()!='arm64e':raise ValueError('requires compiled arm64e diagnostic')
  subprocess.run(['codesign','--verify',str(binary)],check=True)
 out.mkdir(parents=True);shutil.copy2(source/'boot.apfs',out/'boot.apfs');shutil.copytree(source/'helper',out/'helper')
 if poster_library:
  library=userland/'userland/obj/libannibale-sb26.dylib'
  if subprocess.check_output(['lipo','-archs',str(library)],text=True).strip()!='arm64e':raise ValueError('requires arm64e poster library')
  subprocess.run(['codesign','--verify',str(library)],check=True)
  shutil.copy2(library,out/'helper/lib/libannibale-sb26.dylib')
  m['poster_recovery_capable']=True
 m['display_diagnostics']={}
 for name,binary in binaries.items():
  target=out/'helper/bin'/name;shutil.copy2(binary,target)
  m['display_diagnostics']['bin/'+name]=digest(target)
 if poster_library:m['display_diagnostics']['lib/libannibale-sb26.dylib']=digest(out/'helper/lib/libannibale-sb26.dylib')
 if poster_metal:
  name='libannibale-sbmetal-experiment.dylib'
  library=userland/'userland/obj'/name
  if subprocess.check_output(['lipo','-archs',str(library)],text=True).strip()!='arm64e':raise ValueError('requires arm64e Metal registration library')
  subprocess.run(['codesign','--verify',str(library)],check=True)
  target=out/'helper/lib'/name
  shutil.copy2(library,target)
  config=out/'helper/etc/inject.conf'
  registration='/annibale/lib/'+name
  process='MercuryPosterExtension'
  lines=config.read_text().splitlines()
  targets=[process]
  remaining=[]
  for line in lines:
   fields=line.split()
   if fields[:1]==[registration]:
    targets.extend(target for target in fields[1:] if target not in targets)
   else:
    remaining.append(line)
  config.write_text(' '.join([registration,*targets])+'\n'+'\n'.join(remaining)+'\n')
  m['poster_metal']={'path':'lib/'+name,'sha256':digest(target)}
  m['display_diagnostics']['lib/'+name]=digest(target)
 # No rc/jobs changes: diagnostics and synthetic gestures run only on explicit request.
 subprocess.run(['python3',str(userland/'tools/apfs/mkapfs.py'),'-z','--plain','fw','-o',str(out/'helper.apfs'),'Songyuan='+str(out/'helper')],check=True)
 image=out/'helper.apfs'
 if image.stat().st_size>32<<20:raise ValueError('helper exceeds RAM budget')
 m['artifacts']['helper.apfs']={'bytes':image.stat().st_size,'sha256':digest(image)}
 (out/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['source','userland','out']:p.add_argument('--'+name,type=Path,required=True)
 p.add_argument('--poster-library',action='store_true',help='include the explicitly gated 23G90 native extension recovery candidate')
 p.add_argument('--poster-metal',action='store_true',help='register the verified Metal device in MercuryPosterExtension')
 a=p.parse_args();build(a.source.resolve(),a.userland.resolve(),a.out.resolve(),a.poster_library,a.poster_metal)
