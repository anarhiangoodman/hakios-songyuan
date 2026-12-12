#!/usr/bin/env python3
"""Prepare a patched K90 loader source copy; upstream submodules stay unchanged."""
import argparse, hashlib, json, os, shutil, subprocess, tarfile, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()

def prepare(output, build=False):
    upstream = ROOT / 'hackios-xnu-kernel'
    lock = json.loads((ROOT / 'sources.lock.json').read_text())
    commit = subprocess.check_output(['git', '-C', str(upstream), 'rev-parse', 'HEAD'], text=True).strip()
    if commit != lock['repositories']['kernel']['commit']:
        raise RuntimeError('kernel revision differs from sources.lock.json')
    if subprocess.check_output(['git', '-C', str(upstream), 'status', '--porcelain'], text=True).strip():
        raise RuntimeError('upstream kernel submodule is modified')
    output = output.resolve()
    if output.exists(): raise RuntimeError('choose a new, empty output directory')
    output.mkdir(parents=True)
    # The minimal stage1 is built from the original pinned base, not the integrated runtime loader.
    base=lock['repositories']['kernel'].get('upstream_commit',commit)
    with tempfile.TemporaryFile() as f:
        subprocess.run(['git','-C',upstream,'archive',base,'xnuloader'],stdout=f,check=True);f.seek(0)
        with tarfile.open(fileobj=f) as t:t.extractall(output)
    subprocess.run(['git', 'init', '-q', str(output)], check=True)
    patches = []
    for name in (ROOT / 'patches/kernel/series').read_text().splitlines():
        if not name or name.startswith('#'): continue
        p = ROOT / 'patches/kernel' / name
        subprocess.run(['git', '-C', str(output), 'apply', '--check', str(p)], check=True)
        subprocess.run(['git', '-C', str(output), 'apply', str(p)], check=True)
        patches.append({'file': str(p.relative_to(ROOT)), 'sha256': sha(p)})
    manifest = {'target': 'songyuan', 'stage': 'usb-readonly-1', 'upstream_commit': base, 'source_commit':commit, 'patches': patches,
                'hardware_tested': False, 'kernel_boot_enabled': False, 'storage_writes_enabled': False}
    if build:
        env = os.environ.copy()
        env['EXTRA_CFLAGS'] = '-DSONGYUAN_STAGE1'
        env['LOADER_VERSION'] = 'songyuan-stage1'
        env.pop('BUILD_ID', None) # patched source has no upstream commit identity
        with (output / 'build.log').open('w') as log:
            subprocess.run(['bash', 'build.sh'], cwd=output / 'xnuloader', env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
        manifest['artifact_sha256'] = sha(output / 'xnuloader/loader.efi')
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return manifest

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--build', action='store_true')
    a = p.parse_args()
    print(json.dumps(prepare(a.out, a.build), indent=2))
