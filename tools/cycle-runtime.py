#!/usr/bin/env python3
"""Bounded Android → runtime loader → kernel → Android, with private evidence."""
import sys,os,time,json,importlib.util
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from transport import Device
spec=importlib.util.spec_from_file_location('cycle',Path(__file__).with_name('cycle-loader.py'));c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
spec=importlib.util.spec_from_file_location('root',Path(__file__).with_name('inspect-root.py'));r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
import argparse,hashlib
p=argparse.ArgumentParser(description="One bounded RAM-only songyuan runtime candidate test")
p.add_argument('--image',type=Path,required=True);p.add_argument('--payload',type=Path,required=True)
p.add_argument('--report',type=Path,required=True);p.add_argument('--budget',type=int,default=180)
p.add_argument('--diagnostics',action='store_true',help='capture ps and screen once annsh is ready')
p.add_argument('--boot-threads',action='store_true',help='capture SpringBoard threads after ps')
p.add_argument('--sample-every',type=int,default=0,help='repeat ps/thread diagnostics at a bounded interval (at least 90 seconds)')
p.add_argument('--diagnostics-after',type=int,default=0,help='wait this many seconds before ps/screenshot')
p.add_argument('--persistent-data',action='store_true',help='explicitly authorize the already deployed unixnu tail Data for this round')
p.add_argument('--keep-loader',action='store_true',help='leave cleanly returned kernel in resident loader')
p.add_argument('--resume-from',type=Path,help='prior successful keep-loader report directory')
a=p.parse_args()
if not 1<=a.budget<=(900 if a.persistent_data else 240):raise ValueError('unexpected runtime budget')
if a.sample_every and a.sample_every<90:raise ValueError('sampling interval must be at least 90 seconds')
loader_manifest=json.loads(a.image.with_suffix('.json').read_text())
for artifact,stage in [(a.image,'runtime-ready'),(a.payload,'runtime-candidate')]:
 m=json.loads(artifact.with_suffix('.json').read_text())
 if artifact.stat().st_size>50<<20 or m['stage']!=stage or m.get('storage_writes_enabled') is not a.persistent_data:
  raise ValueError('unexpected candidate stage or storage policy')
 if a.persistent_data and (m.get('data_window')!={'offset':16<<30,'bytes':16<<30} or (stage=='runtime-candidate' and 'songyuan_persistent_data=1' not in m.get('cmdline','').split())):raise ValueError('unexpected Data window')
 if stage=='runtime-candidate' and m['budget_seconds']!=a.budget:raise ValueError('host budget differs from kernel return timer')
 if hashlib.sha256(artifact.read_bytes()).hexdigest()!=m['sha256']:raise ValueError('candidate hash changed')
report=a.report;d=Device(report);result={'stage':'runtime-candidate','hardware_verified':False};reset=False
try:
 image_sha=hashlib.sha256(a.image.read_bytes()).hexdigest();result['image_sha256']=image_sha
 if a.resume_from:
  previous=json.loads((a.resume_from/'result.json').read_text())
  if previous.get('left')!='xnuloader' or previous.get('image_sha256')!=image_sha or not previous.get('resources_released'):raise ValueError('prior loader session not reusable')
  before=json.loads((a.resume_from/'root-before.json').read_text());result['root_preflight_inherited']=True
  if d.getvar('result')!=previous['loader_result']:raise ValueError('resident loader state changed')
 else:
  before=r.inspect(d)
  split_layout = before.get('layout') == 'darwin16-darwin_var32'
  split_loader = (loader_manifest.get('storage_layout') == 'darwin16-darwin_var32'
                  or loader_manifest.get('separate_disks') is True)
  if split_layout and not split_loader:
   raise ValueError('runtime loader must support the current darwin root layout')
  serial=os.environ['ANDROID_SERIAL'];d.adb('reboot','bootloader')
  c.wait_for(lambda:serial+'\t' in d.run(['fastboot','devices']),60,'no Android Fastboot')
  d.run(['fastboot','-s',serial,'boot',str(a.image.resolve())],timeout=40)
  c.wait_for(lambda:'xnuloader\t' in d.run(['fastboot','devices']),60,'no RAM loader')
 (report/'root-before.json').write_text(json.dumps(before,indent=2))
 assert d.getvar('platform')=='songyuan' and d.getvar('songyuan-stage')=='runtime-ready'
 d.fb('stage',str(a.payload.resolve()),timeout=40)
 d.fb('oem','run');start=time.monotonic();diagnostics_sent=False;data_checked=False;next_sample=a.diagnostics_after;sample_number=0
 while time.monotonic()-start<a.budget+60:
  time.sleep(3)
  state=d.getvar('result');result['loader_result']=state
  log=d.log();(report/'live.log').write_text(log)
  if state=='running 0 0':
   (report/'kernel-live.log').write_text(log)
   if '=== init:' in log:(report/'userland-live.log').write_text(log)
  if a.persistent_data and not data_checked and 'annsh: ready' in log and state=='running 0 0':
   data_checked=True
   for label,command in [('before','ls /private/var/db/songyuan-persist-check'),('create','mkdir -p /private/var/db/songyuan-persist-check'),('stats','sysctl kern.apfs_wstats')]:
    result['data_'+label+'_reply']=d.fb('oem','sh '+command);time.sleep(2)
    (report/('data-'+label+'.log')).write_text(d.log())
  if a.diagnostics and time.monotonic()-start>=next_sample and (not diagnostics_sent or a.sample_every) and 'annsh: ready' in log and state=='running 0 0':
   sample_number+=1;next_sample=time.monotonic()-start+(a.sample_every or a.budget+60)
   result['ps_command_reply']=d.fb('oem','sh ps');diagnostics_sent=True
   if a.boot_threads:
    time.sleep(2)
    pslog=d.log();(report/'ps.log').write_text(pslog)
    import re
    candidates=re.findall(r'annsh \d+\|\s+(\d+)\s+1\s+.*\sSpringBoard(?:\r?$)',pslog,re.M)
    if candidates:
     result['springboard_threads_reply']=d.fb('oem','sh threads '+candidates[-1])
     time.sleep(2)
     (report/'threads.log').write_text(d.log())
     result['springboard_dump_reply']=d.fb('oem','sh dump '+candidates[-1])
     time.sleep(2)
     (report/'springboard-dump.log').write_text(d.log())
    board=re.findall(r'annsh \d+\|\s+(\d+)\s+1\s+.*\sbackboardd(?:\r?$)',pslog,re.M)
    if board:
     result['backboard_dump_reply']=d.fb('oem','sh dump '+board[-1])
     time.sleep(2)
     (report/'backboard-dump.log').write_text(d.log())
    for name in ['com.apple.datamigrator','com.apple.migrationpluginwrappe','appstored','installcoordinationd','installd','lsd','iconservicesagent','mdmd','profiled','securityd','trustd','useractivityd']:
     found=re.findall(r'annsh \d+\|\s+(\d+)\s+1\s+.*\s'+re.escape(name)+r'(?:\r?$)',pslog,re.M)
     if found:
      d.fb('oem','sh dump '+found[-1]);time.sleep(2)
      (report/(name+'-dump.log')).write_text(d.log())
      d.fb('oem','sh maps '+found[-1]);time.sleep(2)
      (report/(name+'-maps.log')).write_text(d.log())
   d.fb('oem','screenshot');d.fb('get_staged',str(report/'screen.bgra'))
   result['screen_geometry']=d.getvar('screen')
   if a.sample_every:
    import shutil
    snapshot=report/('sample-'+str(sample_number));snapshot.mkdir(exist_ok=True)
    for path in report.glob('*.log'):shutil.copy2(path,snapshot/path.name)
    d.fb('oem','sh sysctl kern.apfs_wstats');time.sleep(2)
    (snapshot/'write-stats.log').write_text(d.log())
  if state!='running 0 0':break
 else:raise RuntimeError('kernel did not return within fixed budget')
 log=d.log();(report/'final.log').write_text(log)
 if '-held' in state or not state.startswith(('returned ','checkpoint ','early-exception ')):
  raise RuntimeError('kernel did not return with resources released: '+state)
 result['kernel_log_present']='Darwin Kernel Version' in log or ((report/'kernel-live.log').exists() and 'Darwin Kernel Version' in (report/'kernel-live.log').read_text())
 result['ios_started']=False # must be established from native launchd and desktop evidence separately
 result['resources_released']=True
 if a.keep_loader:
  if not state.startswith('returned ') or 'songyuan GPU: service stop PASS' not in log:raise ValueError('reuse requires clean return and GPU stop PASS')
  result['left']='xnuloader';result['root_postflight_pending']=True
  (report/'result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2));sys.exit(0)
 d.fb('reboot');reset=True
 c.wait_for(lambda:'device' in d.adb('get-state'),90,'Android did not re-enumerate')
 after=r.inspect(d);assert after==before
 result['root_manifest_unchanged']=True;result['left']='android';result['transport_roundtrip_verified']=True
except Exception as e:
 result['error']=str(e)
 # Do not issue a reset when a running/held kernel owns resources.
 if not reset and '-held' not in result.get('loader_result','') and result.get('loader_result','').startswith(('returned ','checkpoint ','early-exception ','not-started','idle')):
  try:
   d.fb('reboot',timeout=10);reset=True
   c.wait_for(lambda:'device' in d.adb('get-state'),90,'Android recovery timed out')
   result['left']='android'
  except Exception as err:result['recovery_error']=str(err)
 raise
finally:(report/'result.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
