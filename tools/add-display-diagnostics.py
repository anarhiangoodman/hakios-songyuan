#!/usr/bin/env python3
"""Copy a verified RAM helper and add explicit read-only/gesture diagnostics."""
import argparse, hashlib, json, plistlib, shutil, subprocess
from pathlib import Path

def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1<<20),b''):h.update(block)
 return h.hexdigest()

# Keep the copy in the RAM helper. The disk's stock launchd files and
# persistent launchctl overrides are outside this build step.
WALLPAPER_SERVICES = {
    'com.apple.duetexpertd': 'com.apple.duet.expertcenter',
    'com.apple.mobileassetd': 'com.apple.mobileassetd.v2',
}
STOCK_CACHE_23G90 = '2d914782315adeab9c74171f80b89462ed8b4c475339d521c523a414115b4059'
EAGER_START_KEYS = ('RunAtLoad', 'KeepAlive', 'LaunchEvents')

def wallpaper_service_jobs(stock_cache, os_image, userland):
    if stock_cache.stat().st_size > 8 << 20 or digest(stock_cache) != STOCK_CACHE_23G90:
        raise ValueError('wallpaper services require the stock 23G90 launchd cache')
    stock = plistlib.loads(stock_cache.read_bytes())['LaunchDaemons']
    jobs = {}
    for label, mach_service in WALLPAPER_SERVICES.items():
        matches = [job for job in stock.values() if job.get('Label') == label]
        program = '/usr/libexec/' + label.removeprefix('com.apple.')
        if len(matches) != 1:
            raise ValueError('expected a unique stock job for ' + label)
        job = matches[0].copy()
        if (job.get('ProgramArguments') != [program] or job.get('Program', program) != program
                or job.get('Disabled') or job.get('MachServices', {}).get(mach_service) is not True):
            raise ValueError('unexpected stock definition for ' + label)
        subprocess.run(['python3', str(userland/'tools/apfs/apfs.py'), 'stat', str(os_image), program],
                       check=True, stdout=subprocess.DEVNULL)
        for key in EAGER_START_KEYS:
            job.pop(key, None)
        jobs[label] = job
    return jobs

def add_wallpaper_service_jobs(helper, jobs):
    cache_path = helper/'xpc/launchd.plist'
    cache = plistlib.loads(cache_path.read_bytes())
    installed = cache['LaunchDaemons']
    existing_labels = {job.get('Label') for job in installed.values()}
    for label, job in jobs.items():
        filename = label + '.plist'
        path = helper/'LaunchDaemons'/filename
        cache_key = '/System/Library/LaunchDaemons/' + filename
        if label in existing_labels or cache_key in installed or path.exists():
            raise ValueError('wallpaper service already defined: ' + label)
        path.write_bytes(plistlib.dumps(job, fmt=plistlib.FMT_BINARY))
        path.chmod(0o644)
        installed[cache_key] = job
    cache_path.write_bytes(plistlib.dumps(cache, fmt=plistlib.FMT_BINARY))

def build(source,userland,out,poster_library=False,poster_metal=False, wallpaper_cache=None, wallpaper_os=None, metal_bundle=None, metal_air=None):
 m=json.loads((source/'manifest.json').read_text())
 if out.exists() or m['persistent_data'] or m['root_rewritten']:raise ValueError('new RAM-only output required')
 if poster_metal and not m.get('metal'):raise ValueError('poster Metal requires a Metal helper')
 replacements = {
     'lib/AnnibaleMetal.bundle/AnnibaleMetal': metal_bundle,
     'lib/libannibaleair.dylib': metal_air,
 }
 replacements = {relative: binary for relative, binary in replacements.items() if binary}
 for relative, binary in replacements.items():
  expected = m.get('metal', {}).get(relative)
  if not expected or digest(source/'helper'/relative) != expected:
   raise ValueError('replacement requires a verified source binary: ' + relative)
  if subprocess.check_output(['lipo', '-archs', str(binary)], text=True).strip() != 'arm64e':
   raise ValueError('replacement requires arm64e: ' + relative)
  subprocess.run(['codesign', '--verify', str(binary)], check=True)
 if metal_air:
  install_name = subprocess.check_output(['otool', '-D', str(metal_air)], text=True).splitlines()
  if install_name[1:] != ['/annibale/lib/libannibaleair.dylib']:
   raise ValueError('unexpected AIR install name')
 for name in ['boot.apfs','helper.apfs']:
  if digest(source/name)!=m['artifacts'][name]['sha256']:raise ValueError('source hash mismatch')
 if bool(wallpaper_cache) != bool(wallpaper_os):
  raise ValueError('provide both the stock cache and OS image for wallpaper services')
 jobs = {}
 if wallpaper_cache:
  if m.get('os_build') != '23G90':
   raise ValueError('wallpaper services require a 23G90 helper')
  jobs = wallpaper_service_jobs(wallpaper_cache, wallpaper_os, userland)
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
 if jobs:
  add_wallpaper_service_jobs(out/'helper', jobs)
  m['wallpaper_services'] = dict(WALLPAPER_SERVICES)
 for relative, binary in replacements.items():
  target = out/'helper'/relative
  shutil.copy2(binary, target)
  m['metal'][relative] = digest(target)
 # Diagnostics and synthetic gestures run only on explicit request.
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
 p.add_argument('--wallpaper-cache', type=Path, help='stock iOS 26.6.2 (23G90) launchd cache')
 p.add_argument('--wallpaper-os', type=Path, help='matching read-only APFS OS image containing the two daemons')
 p.add_argument('--metal-bundle', type=Path, help='replace the existing Metal bundle executable in the RAM helper')
 p.add_argument('--metal-air', type=Path, help='replace the existing arm64e AIR dylib in the RAM helper')
 a=p.parse_args()
 build(a.source.resolve(), a.userland.resolve(), a.out.resolve(),
       a.poster_library, a.poster_metal, a.wallpaper_cache, a.wallpaper_os, a.metal_bundle, a.metal_air)
