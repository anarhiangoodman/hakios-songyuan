#!/usr/bin/env python3
"""Add freshly built arm64e Metal/AIR libraries and a real readback smoke test."""
import argparse,hashlib,json,plistlib,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def build(source,userland,air,out):
 if out.exists():raise ValueError('new output directory required')
 meta=json.loads((source/'manifest.json').read_text())
 if meta['persistent_data'] or meta['root_rewritten'] or not meta.get('firmware'):raise ValueError('verified RAM firmware source required')
 for name in ['boot.apfs','helper.apfs']:
  if sha(source/name)!=meta['artifacts'][name]['sha256']:raise ValueError('source digest mismatch')
 out.mkdir(parents=True);shutil.copyfile(source/'boot.apfs',out/'boot.apfs');shutil.copytree(source/'helper',out/'helper')
 aux=out/'helper';bundle=aux/'lib/AnnibaleMetal.bundle';bundle.mkdir()
 shutil.copyfile(userland/'userland/obj/AnnibaleMetal',bundle/'AnnibaleMetal');shutil.copyfile(userland/'userland/src/gfx/metal_plugin.plist',bundle/'Info.plist')
 shutil.copyfile(air,aux/'lib/libannibaleair.dylib')
 for p in [bundle/'AnnibaleMetal',aux/'lib/libannibaleair.dylib']:
  arch=subprocess.check_output(['lipo','-archs',p],text=True).strip()
  if arch!='arm64e':raise ValueError('requires arm64e: '+p.name)
  subprocess.run(['codesign','-f','-s','-',p],check=True)
 smoke=aux/'bin/metal-smoke'
 subprocess.run(['xcrun','--sdk','iphoneos','clang','-arch','arm64e','-miphoneos-version-min=26.0','-O1','-fobjc-arc',ROOT/'tools/diagnostics/metal-smoke.m','-framework','Foundation','-framework','Metal','-o',smoke],check=True)
 subprocess.run(['codesign','-f','-s','-',smoke],check=True)
 # Publish the unsupported-compression policy before any QuartzCore dispatch_once.
 skel=(aux/'etc/var.skel').read_text().splitlines()
 for home,uid in [('root',0),('mobile',501)]:
  for suffix in ['', '/Library', '/Library/Preferences']:
   target='/private/var/'+home+suffix
   if not any(line.split('\t')[4:5]==[target] for line in skel):skel.append(f'd\t700\t{uid}\t{uid}\t{target}')
  for domain in ['.GlobalPreferences','com.apple.backboardd','com.apple.coreanimation']:
   rel=f'var/{home}/Library/Preferences/{domain}.plist';p=aux/rel;p.parent.mkdir(parents=True,exist_ok=True)
   obj=plistlib.loads(p.read_bytes()) if p.exists() else {}
   obj['CAEnableIOSurfaceCompression']=False;p.write_bytes(plistlib.dumps(obj,fmt=plistlib.FMT_BINARY))
   target='/private/'+rel
   skel=[line for line in skel if line.split('\t')[4:5]!=[target]]
   skel.append(f'f\t600\t{uid}\t{uid}\t{target}\t/{rel}')
 (aux/'etc/var.skel').write_text('\n'.join(skel)+'\n')
 (aux/'etc/rc').write_text('/annibale/bin/metal-smoke\nexec /sbin/launchd.ios\n')
 subprocess.run(['python3',userland/'tools/apfs/mkapfs.py','-z','--plain','fw','-o',out/'helper.apfs','Songyuan='+str(aux)],check=True)
 p=out/'helper.apfs'
 if p.stat().st_size>32<<20:raise ValueError('helper exceeds RAM budget')
 meta['artifacts']['helper.apfs']={'bytes':p.stat().st_size,'sha256':sha(p)}
 meta['metal']={str(p.relative_to(aux)):sha(p) for p in [smoke,bundle/'AnnibaleMetal',bundle/'Info.plist',aux/'lib/libannibaleair.dylib']}
 (out/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['source','userland','air','out']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();build(a.source,a.userland,a.air,a.out)
