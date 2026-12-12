"""Bounded, serialized Android ADB and xnuloader Fastboot transport."""
import fcntl, json, os, subprocess, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class Device:
    def __init__(self, directory=None):
        self.directory = Path(directory or ROOT/'local/device')
        self.directory.mkdir(parents=True, exist_ok=True)
        self.lock = (ROOT/'local/device.lock').open('a+')
        fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    def run(self, argv, timeout=20, binary=False, check=True, stdout_only=False):
        p = subprocess.run(argv, capture_output=True, timeout=timeout)
        record = {'time': time.time(), 'command': argv, 'returncode': p.returncode,
                  'stdout': '' if binary else p.stdout.decode(errors='replace'),
                  'stderr': p.stderr.decode(errors='replace')}
        with (self.directory/'commands.jsonl').open('a') as f: f.write(json.dumps(record)+'\n')
        if check and p.returncode: raise RuntimeError(record['stderr'])
        return p.stdout if binary else p.stdout.decode(errors='replace')+('' if stdout_only else p.stderr.decode(errors='replace'))
    def adb(self, *args, binary=False, timeout=20):
        serial = os.environ.get('ANDROID_SERIAL')
        if not serial: raise RuntimeError('set ANDROID_SERIAL explicitly; serials are never stored in tracked configuration')
        return self.run(['adb', '-s', serial, *args], binary=binary, timeout=timeout, stdout_only=True)
    def fb(self, *args, timeout=20, check=True):
        return self.run(['fastboot', '-s', 'xnuloader', *args], timeout=timeout, check=check)
    def getvar(self, key):
        output=self.fb('getvar',key)
        for line in output.splitlines():
            if line.startswith(key+':'): return line[len(key)+1:].strip()
        raise RuntimeError('loader did not answer '+key)
    def log(self):
        self.fb('oem','log')
        p=self.directory/'loader.log'
        self.fb('get_staged',str(p))
        return p.read_text(errors='replace')
