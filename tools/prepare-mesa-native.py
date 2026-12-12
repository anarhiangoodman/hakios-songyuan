#!/usr/bin/env python3
"""Prepare pinned Mesa 26.2.5 + fixed userland patches for native arm64e build."""
import argparse,hashlib,shutil,subprocess,tarfile
from pathlib import Path
VERSION='26.2.5'
DIGEST='794b3d1729075dae7ebd47c7283b7ca0cdb5dec668f7f11cc0a5d82f6138a0a5'
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def prepare(archive,userland,out):
 if sha(archive)!=DIGEST:raise ValueError('Mesa archive hash mismatch')
 if out.exists():raise ValueError('new output directory required')
 out.mkdir(parents=True)
 with tarfile.open(archive) as t:
  for item in t.getmembers():
   if item.name.startswith('/') or '..' in Path(item.name).parts:raise ValueError('archive path escape')
  t.extractall(out)
 source=out/('mesa-'+VERSION);patchdir=userland/'tools/mesa'
 patches=sorted(patchdir.glob('*.patch'))+sorted((patchdir/'rebase-26').glob('*.patch'))
 with (out/'patch.log').open('w') as log:
  for p in patches:
   with p.open('rb') as f:subprocess.run(['patch','-s','--fuzz=0','--batch','--no-backup-if-mismatch','-p1'],cwd=source,stdin=f,stdout=log,stderr=log,check=True)
 for name,dest in [('annibale-drm','src/annibale-drm'),('air','src/compiler/air')]:
  target=source/dest
  if target.exists():shutil.rmtree(target)
  shutil.copytree(patchdir/name,target)
 (source/'.annibale-patches').write_text(hashlib.sha256(b''.join(p.read_bytes() for p in patches)).hexdigest()+'\n')
 print(source)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['archive','userland','out']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();prepare(a.archive.resolve(),a.userland.resolve(),a.out.resolve())
