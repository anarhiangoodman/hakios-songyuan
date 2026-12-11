#!/usr/bin/env python3
"""ADB on Android; serialized xnuloader diagnostics and K90-style runtime shell on iOS."""
import argparse, json, subprocess, time
from pathlib import Path
from transport import Device, ROOT

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=ROOT/'local/debug')
    sub=p.add_subparsers(dest='action',required=True)
    sub.add_parser('status');log=sub.add_parser('log');log.add_argument('--seconds',type=int,default=0);sub.add_parser('screenshot')
    shell=sub.add_parser('shell');shell.add_argument('command',nargs='+')
    adb=sub.add_parser('android-shell');adb.add_argument('command',nargs='+')
    a=p.parse_args();d=Device(a.output)
    if a.action=='android-shell': print(d.adb('shell',*a.command));return
    if a.action=='status':
        print(json.dumps({k:d.getvar(k) for k in ['product','platform','songyuan-stage','result','version-bootloader']},indent=2));return
    if a.action=='screenshot':
        d.fb('oem','screenshot');d.fb('get_staged',str(a.output/'screen.bgra'));print(a.output/'screen.bgra');return
    if a.action=='shell':
        command=' '.join(a.command)
        if len(command.encode())>119 or '\n' in command:raise ValueError('use one command of at most 119 UTF-8 bytes')
        stage=d.getvar('songyuan-stage')
        if stage!='runtime':raise RuntimeError('runtime kernel + annsh mailbox are not adapted yet; stage1 has no shell')
        # Preserve upstream mailbox framing and exit-code handling; no Android-shell impersonation.
        tool=ROOT/'upstream/k90-workspace/tools/k90auto/rsh.py'
        subprocess.run(['python3',str(tool),'-',command],check=True,timeout=60);return
    if not 0<=a.seconds<=3600:raise ValueError('log duration must be 0..3600 seconds')
    end=time.monotonic()+a.seconds;previous=''
    while True:
        text=d.log()
        print(text[len(previous):] if text.startswith(previous) else text,flush=True);previous=text
        if time.monotonic()>=end:break
        time.sleep(2)
if __name__=='__main__':main()
