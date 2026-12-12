#!/usr/bin/env python3
"""Add verified local gen80200 firmware to a copied RAM-only stage0 helper."""
import argparse,hashlib,importlib.util,json,shutil,subprocess
from pathlib import Path
spec=importlib.util.spec_from_file_location('fw',Path(__file__).with_name('check-gpu-firmware.py'));fw=importlib.util.module_from_spec(spec);spec.loader.exec_module(fw)
def build(source,directory,userland,out):
    checked=fw.check(directory);meta=json.loads((source/'manifest.json').read_text())
    if meta['persistent_data'] or meta['root_rewritten']:raise ValueError('RAM-only source required')
    if out.exists():raise ValueError('new output directory required')
    for name in ['boot.apfs','helper.apfs']:
        if hashlib.sha256((source/name).read_bytes()).hexdigest()!=meta['artifacts'][name]['sha256']:raise ValueError('source digest changed')
    out.mkdir(parents=True);shutil.copytree(source/'helper',out/'helper');shutil.copyfile(source/'boot.apfs',out/'boot.apfs')
    dest=out/'helper/fw';dest.mkdir(exist_ok=True)
    for name in fw.EXPECTED:shutil.copyfile(directory/name,dest/name)
    subprocess.run(['python3',str(userland/'tools/apfs/mkapfs.py'),'-z','--plain','fw','-o',str(out/'helper.apfs'),'Songyuan='+str(out/'helper')],check=True)
    p=out/'helper.apfs'
    if p.stat().st_size>32<<20:raise ValueError('helper image exceeds RAM budget')
    meta['artifacts']['helper.apfs']={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
    meta['firmware']=checked['files'];(out/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['source','directory','userland','out']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();build(a.source,a.directory,a.userland,a.out)
