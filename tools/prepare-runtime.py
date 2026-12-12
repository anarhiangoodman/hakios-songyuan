#!/usr/bin/env python3
"""Prepare pinned build copies; songyuan branches already contain the integrated runtime port."""
import argparse,hashlib,json,os,subprocess,tarfile,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
    return h.hexdigest()
def prepare(out):
    if out.exists():raise ValueError('choose a new output directory')
    lock=json.loads((ROOT/'sources.lock.json').read_text())['repositories'];reports={}
    for key,name,series in [('kernel','hackios-xnu-kernel','runtime.series'),('userland','hackios-xnu-userland','series')]:
        source=ROOT/name
        if subprocess.check_output(['git','-C',source,'rev-parse','HEAD'],text=True).strip()!=lock[key]['commit']:raise ValueError('unexpected '+key+' revision')
        if subprocess.check_output(['git','-C',source,'status','--porcelain'],text=True).strip():raise ValueError('modified upstream '+key)
    out.mkdir(parents=True)
    for key,name,series in [('kernel','hackios-xnu-kernel','runtime.series'),('userland','hackios-xnu-userland','series')]:
        dest=out/name;dest.mkdir();source=ROOT/name
        with tempfile.TemporaryFile() as f:
            subprocess.run(['git','-C',source,'archive','HEAD'],stdout=f,check=True);f.seek(0)
            with tarfile.open(fileobj=f) as archive:archive.extractall(dest)
        subprocess.run(['git','init','-q',dest],check=True)
        pieces=[]
        integrated=lock[key].get('runtime_integrated',False)
        if integrated:
            expected=lock[key]['integrated_patches']
            entries=[x for x in (ROOT/'patches'/key/series).read_text().splitlines() if x and not x.startswith('#')]
            if entries!=[x['file'] for x in expected] or any(sha(ROOT/'patches'/key/x['file'])!=x['sha256'] for x in expected):raise ValueError('historical patch series differs from integrated '+key)
        for entry in (ROOT/'patches'/key/series).read_text().splitlines():
            if not entry or entry.startswith('#'):continue
            patch=ROOT/'patches'/key/entry
            if integrated:
                pieces.append({'file':str(patch.relative_to(ROOT)),'sha256':sha(patch),'already_integrated':True});continue
            subprocess.run(['git','-C',dest,'apply','--whitespace=nowarn','--check',patch],check=True)
            subprocess.run(['git','-C',dest,'apply','--whitespace=nowarn',patch],check=True)
            pieces.append({'file':str(patch.relative_to(ROOT)),'sha256':sha(patch)})
        reports[key]={'source_commit':lock[key]['commit'],'upstream_commit':lock[key].get('upstream_commit',lock[key]['commit']),'runtime_integrated':integrated,'patches':pieces}
    report={'target':'songyuan','stage':'runtime-candidate','sources':reports,'hardware_tested':False,'storage_writes_enabled':False}
    (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args();print(json.dumps(prepare(a.out.resolve()),indent=2))
