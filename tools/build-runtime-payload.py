#!/usr/bin/env python3
"""Package the SM8850 runtime candidate, with optional SHNGROOT/RAM-Data userland."""
import argparse,hashlib,json,subprocess,time
from pathlib import Path

def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
 return h.hexdigest()
def package(source,kernel,out,stage0,budget,epoch,gpu_probe=False,gpu_power_probe=False,gpu_register_probe=False,gpu_smmu_probe=False,gmu_stage=0,ramdata_mb=0,persistent_data=False,setup_diagnostics=False,touch=False,touch_phase=0,touch_trace=False,touch_gpio=False,touch_dma_probe=False,separate_disks=False,cpus=1,buttons=False,verbose_boot=False,touch_idle=False,display_hz=60,poster_recovery=False,native_scanout_probe=False,frame_pacing_immediate=False,gpu_perf=None,native_scanout=False,cpufreq=None,fb_dcs=None,battery=False,tu_debug=None,tu_cb_off=False,adsp=False,speaker=False,pcie=None,metal_flow=None,poster_prewarm=False):
 if budget!=0 and not 10<=budget<=(900 if persistent_data else 240):raise ValueError('budget must be 10..240 seconds, or at most 900 for persistent Data')
 if separate_disks and not persistent_data:raise ValueError('separate disks require persistent Data')
 if cpus not in (1,8):raise ValueError('cpus must be 1 or explicitly requested 8')
 if display_hz not in (60,120,185):raise ValueError('display Hz must be 60, 120, or 185')
 files={'kernel':kernel}
 cmd=f'bootcpu=7 cpus={cpus} ufs=2 ufs_native=0 autounlock=0'
 cmd+=f' fb_hz={display_hz} fb_ca_hz={display_hz}'
 if frame_pacing_immediate:cmd+=' fb_beat=0'
 if native_scanout_probe:cmd+=' songyuan_dpu_probe=1 songyuan_scanout_fence=1'
 if native_scanout:cmd+=' songyuan_scanout=1'
 if cpufreq is not None:
  if cpufreq not in (0,1,2,3):raise ValueError('cpufreq must be 0, 1, 2 or 3')
  cmd+=f' cpufreq={cpufreq}'
 if fb_dcs is not None:
  if fb_dcs not in (0,1,2,3,4):raise ValueError('fb_dcs must be 0..4')
  cmd+=f' fb_dcs={fb_dcs}'
 if battery:cmd+=' battery=1'
 if tu_debug is not None:
  if not tu_debug or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789,_' for c in tu_debug):raise ValueError('tu_debug must be a comma-separated list of Turnip flags')
  cmd+=f' tu-debug={tu_debug}'
 if tu_cb_off:cmd+=' tu-cb=0'
 if adsp:cmd+=' annibale_adsp=1'
 if speaker:cmd+=' annibale_speaker=1'
 if pcie is not None:
  if not 0<=pcie<=10:raise ValueError('pcie step must be 0..10')
  cmd+=f' pcie={pcie}'
 if metal_flow is not None:
  if not 0<=metal_flow<=7:raise ValueError('metal_flow must be 0..7')
  cmd+=f' metal-flow={metal_flow}'
 if verbose_boot:cmd+=' -enable_kprintf_spam'
 if buttons:cmd+=' songyuan_buttons=1'
 if touch_idle and not touch:raise ValueError('touch idle requires touch enabled')
 if touch_idle:cmd+=' touch_irq_idle=1'
 if budget:cmd+=f' loader_return_after={budget}'
 if setup_diagnostics:cmd+=' applog=1 applog_name=Setup,mobileactivationd,mdmd,profiled,dmd,securityd'
 if stage0:
  manifest=json.loads((stage0/'manifest.json').read_text())
  if manifest['persistent_data'] or manifest['root_rewritten']:raise ValueError('requires RAM-only stage0')
  for entry,name in [('rdimage','boot.apfs'),('ramdisk','helper.apfs')]:
   p=stage0/name
   if sha(p)!=manifest['artifacts'][name]['sha256']:raise ValueError('stage0 hash changed')
   files[entry]=p
  cmd+=' root_apfs=ufs_root_os launchd_unsecure_cache=1 songyuan_epoch='+str(epoch)
 else:cmd+=' -v'
 if poster_prewarm and poster_recovery:raise ValueError('choose one poster initialization mode')
 if poster_prewarm:
  if not stage0 or not manifest.get('poster_prewarm_capable'):raise ValueError('poster prewarm requires matching helper')
  cmd+=' songyuan_poster_prewarm=1'
 if poster_recovery:
  if not stage0 or not manifest.get('poster_recovery_capable'):raise ValueError('poster recovery requires matching helper')
  cmd+=' songyuan_poster_recover=1'
 if touch:
  if not stage0 or manifest.get('touch',{}).get('sha256')!='82b0644bd7e79a055c0e8895040cf9784ce45305d8500149ff24aab167acb375':raise ValueError('touch requires verified songyuan PRAM helper')
  cmd+=' songyuantouch=1'
  if touch_trace:cmd+=' touch_trace=1'
  if touch_dma_probe:
   if touch_gpio or not (touch_phase or touch_trace):raise ValueError('DMA probe requires a phase gate or first-transfer trace, without --touch-gpio')
   cmd+=' touch_gpio=0'
  else:cmd+=' touch_gpio=1'
  if touch_phase:
   if not 1<=touch_phase<=14:raise ValueError('touch phase must be 1..14')
   cmd+=' touch_phase='+str(touch_phase)
 if persistent_data:
  if not stage0 or not manifest.get('persistent_data_capable') or ramdata_mb:raise ValueError('requires persistent-capable init and no RAM override')
  cmd+=' songyuan_persistent_data=1'
 if sum(map(bool,[gpu_probe,gpu_power_probe,gpu_register_probe,gpu_smmu_probe,gmu_stage]))>1:raise ValueError('choose only one GPU experiment')
 if gmu_stage not in (0,5,6,7,8,9,10,11,12,13,14):raise ValueError('GMU stage must be 5, 6 or 7')
 if gmu_stage:
  if not stage0 or 'firmware' not in manifest:raise ValueError('requires verified firmware helper')
  cmd+=f' adreno={gmu_stage} adreno_return=1'
  if manifest.get('metal'):
   if gmu_stage!=14:raise ValueError('Metal helper requires service stage 14')
   cmd+=' metal=1 metal_native=1'
   if ramdata_mb:
    if ramdata_mb not in (2048,2560,3072):raise ValueError('unsupported RAM Data budget')
    cmd+=f' songyuan_ramdata_mb={ramdata_mb}'
 if gpu_perf is not None:
  if gmu_stage!=14 or not 1<=gpu_perf<=18:raise ValueError('choose a verified songyuan OPP 1..18 with GPU service stage 14')
  cmd+=f' gpu_perf={gpu_perf}'
 if gpu_smmu_probe:cmd+=' adreno=4 adreno_return=1'
 if gpu_register_probe:cmd+=' adreno=3 adreno_return=1'
 if gpu_power_probe:cmd+=' adreno=2 adreno_return=1'
 if gpu_probe:cmd+=' adreno=1 adreno_return=1'
 if any(p.stat().st_size>50<<20 for p in files.values()):raise ValueError('component exceeds bounded size')
 out.parent.mkdir(parents=True,exist_ok=True)
 subprocess.run(['python3',source/'xnuloader/mkpayload.py','-o',out,*[k+'='+str(v.resolve()) for k,v in files.items()],'--identity','v54','--exact-cmd',cmd,'--cmdline',cmd],check=True)
 if out.stat().st_size>50<<20:raise ValueError('payload exceeds 50 MiB host budget')
 report={'touch_irq_idle':touch_idle,'buttons_enabled':buttons,'verbose_boot':verbose_boot,'cpus':cpus,'stage':'runtime-candidate','identity':'v54','sha256':sha(out),'bytes':out.stat().st_size,'budget_seconds':budget,'cmdline':cmd,'display_hz':display_hz,'frame_pacing_immediate':frame_pacing_immediate,'gpu_perf':gpu_perf,'poster_recovery':poster_recovery,'poster_prewarm':poster_prewarm,'native_scanout_probe':native_scanout_probe,'native_scanout':native_scanout,'cpufreq':cpufreq,'fb_dcs':fb_dcs,'battery_enabled':battery,'tu_debug':tu_debug,'tu_cb_off':tu_cb_off,'adsp_enabled':adsp,'speaker_enabled':speaker,'pcie':pcie,'metal_flow':metal_flow,'components':{k:{'bytes':v.stat().st_size,'sha256':sha(v)} for k,v in files.items()},'storage_writes_enabled':persistent_data,'data_window':{'offset':0 if separate_disks else 16<<30,'bytes':32<<30 if separate_disks else 16<<30} if persistent_data else None,'separate_disks':separate_disks,'hardware_tested':False,'touch_enabled':touch,'gpu_probe':f'gmu-l{gmu_stage}' if gmu_stage else 'smmu-l4' if gpu_smmu_probe else 'registers-l3' if gpu_register_probe else 'cx-power-l2' if gpu_power_probe else 'read-only-l1' if gpu_probe else None}
 out.with_suffix('.json').write_text(json.dumps(report,indent=2)+'\n');return report
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['source','kernel','out']:p.add_argument('--'+name,type=Path,required=True)
 p.add_argument('--stage0',type=Path);p.add_argument('--budget',type=int,default=180);p.add_argument('--epoch',type=int,default=int(time.time()))
 p.add_argument('--gpu-probe',action='store_true',help='read-only L1 diagnostic; returns before userland')
 p.add_argument('--gpu-power-probe',action='store_true',help='CX-only L2 on/off with checked rollback; no DMA')
 p.add_argument('--gpu-register-probe',action='store_true',help='CX/branch register access with rollback; no DMA')
 p.add_argument('--gpu-smmu-probe',action='store_true',help='context setup/teardown while CM3 stays reset')
 p.add_argument('--gmu-stage',type=int,choices=[5,6,7,8,9,10,11,12,13,14],default=0,help='GMU firmware load (5) or bounded boot/reset (6)')
 p.add_argument('--ramdata-mb',type=int,choices=[2048,2560,3072],default=0,help='explicit experimental RAM Data cap; kernel clamps to half RAM')
 p.add_argument('--persistent-data',action='store_true',help='use explicitly deployed 16 GiB unixnu Data tail')
 p.add_argument('--setup-diagnostics',action='store_true',help='route targeted Setup/activation/MDM os_log to console through upstream exec support')
 p.add_argument('--separate-disks',action='store_true',help='validated darwin16/darwin_var32 GPT layout')
 p.add_argument('--touch-dma-probe',action='store_true',help='explicit unverified GPI DMA experiment; requires --touch-phase or --touch-trace')
 p.add_argument('--touch-gpio',action='store_true',help='diagnostic software SPI without GPI/SMMU DMA')
 p.add_argument('--touch-trace',action='store_true',help='pause/log first SPI transfer for bounded live diagnostics')
 p.add_argument('--touch-phase',type=int,choices=range(1,15),default=0,help='stop touch worker before this initialization phase; no device reset')
 p.add_argument('--touch-idle',action='store_true',help='IRQ-gated software SPI idle polling candidate')
 p.add_argument('--buttons',action='store_true',help='explicit songyuan PMK8850 read-only power/resin input candidate')
 p.add_argument('--verbose-boot',action='store_true',help='enable verbose kernel printing for a diagnostic run')
 p.add_argument('--native-scanout-probe',action='store_true',help='read-only SM8850 DPU/SMMU discovery and strict GPU fence handoff; no zero-copy writes')
 p.add_argument('--native-scanout',action='store_true',help='opt in to SM8850 dual-VIG zero-copy IOSurface scanout')
 p.add_argument('--poster-prewarm',action='store_true',help='request native PosterBoard initialization from SpringBoard')
 p.add_argument('--poster-recovery',action='store_true',help='bounded native PosterBoard extension initialization retry for 23G90')
 p.add_argument('--display-hz',type=int,choices=[60,120,185],default=60,help='frame pacing and CoreAnimation interval; does not reprogram panel hardware')
 p.add_argument('--frame-pacing-immediate',action='store_true',help='present after GPU completion without waiting for a second software beat')
 p.add_argument('--gpu-perf',type=int,choices=range(1,19),help='optional fixed GPU OPP 1..18 (160..1200 MHz); omit for 160-1200 MHz DCVS')
 p.add_argument('--cpufreq',type=int,choices=[0,1,2,3],help='SM8850 pdp-scmi cpufreq mode (0 off, 1 governor, 2 read-only probe, 3 ceiling)')
 p.add_argument('--fb-dcs',type=int,choices=[0,1,2,3,4],help='DSI0 panel brightness DCS mode (0 off, 1-3 probe, 4 active)')
 p.add_argument('--battery',action='store_true',help='enable BQ27Z561 battery gauge polling on GPIO52/53')
 p.add_argument('--tu-debug',type=str,help='override Turnip TU_DEBUG flags (e.g. gmem,nocb or sysmem)')
 p.add_argument('--tu-cb-off',action='store_true',help='disable Turnip concurrent binning (tu-cb=0)')
 p.add_argument('--adsp',action='store_true',help='opt in to SM8850 LPASS ADSP PAS boot (annibale_adsp=1)')
 p.add_argument('--speaker',action='store_true',help='opt in to AudioReach + TFA98xx speaker output (annibale_speaker=1)')
 p.add_argument('--pcie',type=int,choices=range(0,11),help='opt in to PCIe0/Peach WLAN survey step 0..10 (pcie=N)')
 p.add_argument('--metal-flow',type=int,choices=range(0,8),help='NativeAdrenoMetal flow bitmask (4 = sync commit + warm pass)')
 p.add_argument('--cpus',type=int,choices=[1,8],default=1,help='CPU count; 8 is explicit SMP test')
 p.add_argument('--touch',action='store_true',help='opt in to songyuan FocalTech candidate with verified PRAM helper')
 a=p.parse_args();print(json.dumps(package(a.source.resolve(),a.kernel.resolve(),a.out.resolve(),a.stage0.resolve() if a.stage0 else None,a.budget,a.epoch,a.gpu_probe,a.gpu_power_probe,a.gpu_register_probe,a.gpu_smmu_probe,a.gmu_stage,a.ramdata_mb,a.persistent_data,a.setup_diagnostics,a.touch,a.touch_phase,a.touch_trace,a.touch_gpio,a.touch_dma_probe,a.separate_disks,a.cpus,a.buttons,a.verbose_boot,a.touch_idle,a.display_hz,a.poster_recovery,a.native_scanout_probe,a.frame_pacing_immediate,a.gpu_perf,a.native_scanout,a.cpufreq,a.fb_dcs,a.battery,a.tu_debug,a.tu_cb_off,a.adsp,a.speaker,a.pcie,a.metal_flow,a.poster_prewarm),indent=2))
