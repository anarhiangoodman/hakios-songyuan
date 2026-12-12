#!/usr/bin/env python3
"""Make a RAM helper candidate with the stock cache-only dmd service and opt-in preference tool."""
import argparse,hashlib,json,plistlib,shutil,subprocess
from pathlib import Path

def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for data in iter(lambda:f.read(1<<20),b''):h.update(data)
 return h.hexdigest()
def prepare(stage0,apple_cache,os_image,userland,out):
 if out.exists():raise ValueError('choose a new output directory')
 m=json.loads((stage0/'manifest.json').read_text())
 if m.get('os_build')!='23G90' or m.get('root_rewritten') or m.get('persistent_data'):raise ValueError('requires RAM-only 23G90 helper')
 for name,info in m['artifacts'].items():
  p=stage0/name
  if p.stat().st_size>32<<20 or digest(p)!=info['sha256']:raise ValueError('input artifact mismatch')
 cache=plistlib.loads(apple_cache.read_bytes())
 jobs=[j for j in cache['LaunchDaemons'].values() if j.get('Label')=='com.apple.dmd']
 if len(jobs)!=1:raise ValueError('requires unique stock dmd job')
 job=jobs[0]
 if job.get('ProgramArguments')!=['/usr/libexec/dmd'] or not job.get('MachServices',{}).get('com.apple.dmd') or job.get('Disabled'):raise ValueError('unexpected dmd definition')
 subprocess.run(['python3',str(userland/'tools/apfs/apfs.py'),'stat',str(os_image),'/usr/libexec/dmd'],check=True,stdout=subprocess.DEVNULL)
 binary=userland/'userland/obj/songyuan-setup-prefs'
 if not binary.is_file():raise ValueError('compile songyuan-setup-prefs first')
 out.mkdir(parents=True);shutil.copy2(stage0/'boot.apfs',out/'boot.apfs');shutil.copytree(stage0/'helper',out/'helper')
 helper=out/'helper'
 job['StandardOutPath']=job['StandardErrorPath']='/dev/console'
 (helper/'LaunchDaemons/com.apple.dmd.plist').write_bytes(plistlib.dumps(job,fmt=plistlib.FMT_BINARY))
 # Normal runs do not need the previous targeted log flood. Daemon policy is retained.
 for name in ['com.apple.dmd','com.apple.devicemanagementclient.mdmd','com.apple.managedconfiguration.profiled','com.apple.mobileactivationd','com.apple.securityd']:
  path=helper/'LaunchDaemons'/(name+'.plist')
  if not path.exists():continue
  item=plistlib.loads(path.read_bytes());env=item.get('EnvironmentVariables',{})
  for key in ['OS_ACTIVITY_DT_MODE','ACTIVITY_LOG_STDERR','CFLOG_FORCE_STDERR']:env.pop(key,None)
  path.write_bytes(plistlib.dumps(item,fmt=plistlib.FMT_BINARY));path.chmod(0o644)
 shutil.copy2(binary,helper/'bin/songyuan-setup-prefs')
 subprocess.run(['python3',str(userland/'userland/mkcache.py'),str(apple_cache),str(helper/'LaunchDaemons'),str(helper/'xpc/launchd.plist')],check=True)
 subprocess.run(['python3',str(userland/'tools/apfs/mkapfs.py'),'-z','--plain','fw','-o',str(out/'helper.apfs'),'Songyuan='+str(helper)],check=True)
 p=out/'helper.apfs';m['artifacts']['helper.apfs']={'bytes':p.stat().st_size,'sha256':digest(p)}
 m['daemon_diagnostics']=[];m['setup_service']={'label':'com.apple.dmd','source_cache_sha256':digest(apple_cache),'program':'/usr/libexec/dmd'}
 m['setup_preferences']={'tool':'bin/songyuan-setup-prefs','sha256':digest(binary),'applied':False,'build':'23G90'}
 (out/'manifest.json').write_text(json.dumps(m,indent=2)+'\n');return m
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for k in ['stage0','apple-cache','os-image','userland','out']:p.add_argument('--'+k,type=Path,required=True)
 a=p.parse_args();print(json.dumps(prepare(a.stage0.resolve(),a.apple_cache.resolve(),a.os_image.resolve(),a.userland.resolve(),a.out.resolve()),indent=2))
