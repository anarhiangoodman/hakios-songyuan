#!/usr/bin/env python3
"""Prepare three reviewable source copies and a Setup diagnostic helper, offline only."""
import argparse,hashlib,json,plistlib,shutil,subprocess,tarfile,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def run(a):subprocess.run([str(x) for x in a],check=True)
def main(a):
 if a.out.exists():raise ValueError('choose a new output directory')
 expected=json.loads((ROOT/'sources.lock.json').read_text())['repositories']['TrollStore']['commit']
 actual=subprocess.check_output(['git','-C',ROOT/'TrollStore','rev-parse','HEAD'],text=True).strip()
 if actual!=expected or subprocess.check_output(['git','-C',ROOT/'TrollStore','status','--porcelain'],text=True).strip():raise ValueError('requires pristine pinned TrollStore')
 run(['python3',ROOT/'tools/prepare-runtime.py','--out',a.out])
 dest=a.out/'TrollStore';dest.mkdir()
 with tempfile.TemporaryFile() as f:
  subprocess.run(['git','-C',ROOT/'TrollStore','archive','HEAD'],stdout=f,check=True);f.seek(0)
  with tarfile.open(fileobj=f) as t:t.extractall(dest)
 manifest=json.loads((a.out/'manifest.json').read_text());manifest['sources']['trollstore']={'upstream_commit':expected,'patches':[],'status':'audited-not-ported-not-built'};(a.out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 (dest/'SONGYUAN.md').write_text('''# songyuan offline review

Prepared from the pinned source; not built or installed. Requires pinned ChOma and Theos. Build arm64e app/helper separately using an available SDK. RootHelper system-app persistence replacement is incompatible with the read-only OS window; do not run it. Use writable Data application containers and verify LaunchServices registration before deployment. No CoreTrust exploit or installer is executed by preparation.
''')
 for name in ['hackios-xnu-kernel','hackios-xnu-userland']:
  (a.out/name/'SONGYUAN.md').write_text('# songyuan source snapshot\n\nThis isolated copy includes the ordered songyuan patches from the parent workspace. See its manifest.json for base revision and patch SHA-256. It is not the pristine submodule and has not been tested on hardware in this revision.\n')
 if a.stage0:
  out=a.out/'stage0-setup-diagnostic';shutil.copytree(a.stage0,out)
  helper=out/'helper';cache=helper/'xpc/launchd.plist';obj=plistlib.loads(cache.read_bytes());labels={'com.apple.Setup','com.apple.mobileactivationd','com.apple.devicemanagementclient.mdmd','com.apple.managedconfiguration.profiled','com.apple.dmd','com.apple.securityd'};changed=[]
  for key,job in obj['LaunchDaemons'].items():
   if job.get('Label') in labels:
    job.setdefault('EnvironmentVariables',{})['OS_ACTIVITY_DT_MODE']='YES';job['EnvironmentVariables']['ACTIVITY_LOG_STDERR']='1';job['EnvironmentVariables']['CFLOG_FORCE_STDERR']='1';changed.append(job.get('Label',key))
  cache.write_bytes(plistlib.dumps(obj,fmt=plistlib.FMT_BINARY));(out/'helper.apfs').unlink()
  run(['python3',a.out/'hackios-xnu-userland/tools/apfs/mkapfs.py','-z','-o',out/'helper.apfs','Songyuan='+str(helper)])
  m=json.loads((out/'manifest.json').read_text());p=out/'helper.apfs';m['artifacts'][p.name]={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()};m['daemon_diagnostics']=changed;m['setup_diagnostics_note']='Setup is dynamically launched: requires payload --setup-diagnostics, not just launchd cache edits';(out/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
 print('Prepared offline source copies; no device access, build, install or push')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);p.add_argument('--stage0',type=Path);main(p.parse_args())
