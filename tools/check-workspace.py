#!/usr/bin/env python3
"""Read-only checks of pinned sources, public links and local-data exclusion."""
import json, pathlib, re, subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1]

def check():
    lock=json.loads((ROOT/'sources.lock.json').read_text());errors=[]
    for name,e in lock['repositories'].items():
        p=ROOT/e['path'];actual=subprocess.check_output(['git','-C',str(p),'rev-parse','HEAD'],text=True).strip()
        if actual!=e['commit']:errors.append(name+': revision mismatch')
        if subprocess.check_output(['git','-C',str(p),'status','--porcelain'],text=True).strip():errors.append(name+': submodule modified')
    paths=subprocess.check_output(['git','-C',str(ROOT),'ls-files','--cached','--others','--exclude-standard'],text=True).splitlines()
    seen=set()
    for f in paths:
        if f in seen:continue
        seen.add(f);p=ROOT/f
        if not p.is_file():continue
        if f.startswith(('local/','out/')):errors.append('local artifact tracked: '+f)
        if p.suffix in {'.py','.sh','.md','.json','.patch'}:
            text=p.read_text(errors='replace')
            if re.search(r'/Users/[A-Za-z0-9_.-]+/',text):errors.append('personal absolute path: '+f)
        if p.suffix=='.md':
            for target in re.findall(r'\]\(([^)]+)\)',p.read_text()):
                if '://' in target or target.startswith('#'):continue
                if not (p.parent/target.split('#')[0]).exists():errors.append('broken link: '+f+' -> '+target)
    for error in errors:print('FAIL:',error)
    if errors:raise SystemExit(1)
    print('Pinned upstream sources, local links and public-path checks: PASS')
if __name__=='__main__':check()
