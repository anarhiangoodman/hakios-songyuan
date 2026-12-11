#!/usr/bin/env python3
"""One unattended Android -> RAM-only songyuan stage1 -> optional Android cycle."""
import argparse, hashlib, importlib.util, json, os, subprocess, time
from pathlib import Path
from transport import Device

def wait_for(fn, seconds, description):
    until=time.monotonic()+seconds
    while time.monotonic()<until:
        try:
            if fn(): return
        except (RuntimeError, subprocess.TimeoutExpired):
            pass # USB identity transitions are transient until the fixed deadline.
        time.sleep(.5)
    raise TimeoutError(description)

def boot(image, report, return_android=False):
    report.mkdir(parents=True,exist_ok=True);d=Device(report);out={'stage':'usb-readonly-1','root_rewritten':False,'slot_changed':False}
    reset_requested=False
    serial=os.environ.get('ANDROID_SERIAL')
    if not serial: raise RuntimeError('ANDROID_SERIAL is required')
    try:
        spec=importlib.util.spec_from_file_location('inspect_root',Path(__file__).with_name('inspect-root.py'))
        mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        root=mod.inspect(d);(report/'root-before.json').write_text(json.dumps(root,indent=2)+'\n')
        if image.stat().st_size > 16 << 20: raise ValueError('stage1 image unexpectedly large')
        m=json.loads(image.with_suffix('.json').read_text())
        if hashlib.sha256(image.read_bytes()).hexdigest()!=m['sha256'] or m['stage']!='usb-readonly-1': raise ValueError('image identity mismatch')
        d.adb('reboot','bootloader')
        wait_for(lambda: serial+'\t' in d.run(['fastboot','devices']),60,'Android did not reach Fastboot')
        # No set_active, flash, erase, GPT update or partition write exists in this tool.
        d.run(['fastboot','-s',serial,'boot',str(image.resolve())],timeout=40)
        wait_for(lambda:'xnuloader\t' in d.run(['fastboot','devices']),60,'stage1 loader did not enumerate')
        values={key:d.getvar(key) for key in ['product','platform','songyuan-stage','version-bootloader','build-id','result','screen']}
        if values['platform']!='songyuan' or values['songyuan-stage']!='usb-readonly-1' or values['product']!='xnuloader': raise ValueError('wrong loader identity')
        out['loader']=values;out['image_sha256']=m['sha256']
        log=d.log()
        if 'songyuan stage1: read-only USB' not in log: raise ValueError('missing stage1 log marker')
        out['hardware_verified']=True;out['loader_usb_verified']=True
        # Exercise a forbidden command with no side effect; it must be refused before dispatch.
        refusal=d.fb('oem','songyuan-denied-test',check=False)
        if 'songyuan stage1: read-only USB commands only' not in refusal: raise ValueError('readonly command gate not verified')
        out['unsafe_command_gate_verified']=True
        if return_android:
            d.fb('reboot');reset_requested=True
            wait_for(lambda:'device' in d.adb('get-state'),75,'Android did not re-enumerate')
            after=mod.inspect(d);(report/'root-after.json').write_text(json.dumps(after,indent=2)+'\n')
            if after!=root: raise ValueError('root preflight changed across the stage1 cycle')
            out['root_manifest_unchanged']=True;out['left']='android'
        else:out['left']='xnuloader-stage1'
    except Exception as e:
        out['error']=str(e);out['hardware_verified']=False
        # Bounded best-effort software recovery; no slot changes and no persistent writes.
        try:
            if reset_requested:
                raise RuntimeError('reset already requested; no duplicate reboot sent during USB transition')
            listed=d.run(['fastboot','devices'])
            if 'xnuloader\t' in listed:d.fb('reboot',timeout=12)
            elif serial+'\t' in listed:d.run(['fastboot','-s',serial,'reboot'],timeout=12)
        except Exception as recovery:out['recovery_error']=str(recovery)
        raise
    finally:
        (report/'result.json').write_text(json.dumps(out,indent=2)+'\n')
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--image',type=Path,required=True);p.add_argument('--report',type=Path,required=True);p.add_argument('--return-android',action='store_true');a=p.parse_args()
    print(json.dumps(boot(a.image,a.report,a.return_android),indent=2))
