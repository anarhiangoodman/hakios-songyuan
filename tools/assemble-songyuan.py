#!/usr/bin/env python3
"""Pull songyuan (SM8850) device firmware + factory Wi-Fi MAC and assemble local boot artifacts.

usage:
  assemble-songyuan.py wifi-mac --serial SERIAL -o FILE
  assemble-songyuan.py pull-fw --serial SERIAL -o DIR [--skip-partitions]
  assemble-songyuan.py build --kernel FILE --stage0 DIR --fw DIR --wifi-mac-file FILE -o DIR
                             [--loader-shell FILE] [--native-scanout] [--budget SECONDS]

Firmware dumps and wifi-mac.txt stay local (never commit to git).
"""
import argparse
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KERNEL_REPO = ROOT / 'hackios-xnu-kernel'
sys.path.insert(0, str(KERNEL_REPO / 'xnuloader'))

GPU_FILES = (
    ('/odm/firmware/gen80200_zap.mbn', 'gen80200_zap.mbn'),
    ('/vendor/firmware/gen80200_gmu.bin', 'gen80200_gmu.bin'),
    ('/vendor/firmware/gen80200_sqe.fw', 'gen80200_sqe.fw'),
    ('/vendor/firmware/gen80200_aqe.fw', 'gen80200_aqe.fw'),
)
IRIS_FILES = (
    ('/odm/firmware/vpu40_2v.mbn', 'vpu40_2v.mbn'),
)
CAMERA_ROLES = ('front_a', 'wide_a', 'ultra_a', 'tele_a')
CAMERA_FILES = tuple(
    (f'/odm/lib64/camera/com.qti.{kind}.songyuan_{role}.bin', f'camera/com.qti.{kind}.songyuan_{role}.bin')
    for role in CAMERA_ROLES
    for kind in ('sensormodule', 'tuned')
)
PARTITIONS = (
    ('/dev/block/by-name/modem_a', 'modem_a.img.gz'),
    ('/dev/block/by-name/bluetooth_a', 'bluetooth_a.img.gz'),
)


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def parse_permanent_mac(output: str) -> str:
    from wifi_mac import normalize_factory_mac

    text = output.strip()
    if len(text.splitlines()) != 1:
        raise ValueError('expected single-line MAC output')
    prefix = 'Permanent address: '
    if text.startswith(prefix):
        text = text[len(prefix):].strip()
    return normalize_factory_mac(text)


def write_private_file(output: Path, content: str) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, mode='w', encoding='ascii', delete=False) as f:
            tmp = Path(f.name)
            os.fchmod(f.fileno(), 0o600)
            f.write(content)
        os.replace(tmp, output)
        tmp = None
    finally:
        if tmp is not None and tmp.exists():
            tmp.unlink()


def export_wifi_mac(serial: str, output: Path) -> Path:
    if not serial.strip():
        raise SystemExit('an Android device serial is required')
    probes = (
        ['adb', '-s', serial, 'shell', 'ethtool', '-P', 'wlan0'],
        ['adb', '-s', serial, 'shell', 'su', '-c', 'ethtool -P wlan0'],
        ['adb', '-s', serial, 'shell', 'su', '-c', 'cat /sys/class/net/wlan0/address'],
    )
    address = None
    for cmd in probes:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=20, check=False)
        if res.returncode != 0 or not res.stdout.strip():
            continue
        try:
            address = parse_permanent_mac(res.stdout)
            break
        except ValueError:
            continue
    if address is None:
        raise SystemExit('could not read one valid permanent wlan0 address from Android')
    write_private_file(output, address + '\n')
    print(f'assemble-songyuan: saved permanent wlan0 address -> {output} (mode 0600)', flush=True)
    return output


def adb_pull_root_file(serial: str, remote: str, local: Path) -> None:
    local.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(['adb', '-s', serial, 'pull', remote, str(local)],
                         capture_output=True, text=True, timeout=60, check=False)
    if res.returncode == 0 and local.is_file() and local.stat().st_size > 0:
        return
    # Fall back to su-cat streaming when /odm or /vendor restricts shell read access.
    tmp = local.with_suffix(local.suffix + '.part')
    with tmp.open('wb') as out:
        p = subprocess.run(['adb', '-s', serial, 'exec-out', f'su -c "cat {remote}"'],
                           stdout=out, stderr=subprocess.PIPE, timeout=60, check=False)
    if p.returncode != 0 or tmp.stat().st_size == 0:
        if tmp.exists():
            tmp.unlink()
        raise SystemExit(f'failed to pull {remote}: {p.stderr.decode(errors="replace").strip()}')
    os.replace(tmp, local)


def adb_pull_partition_gz(serial: str, device_path: str, local_gz: Path) -> None:
    local_gz.parent.mkdir(parents=True, exist_ok=True)
    tmp = local_gz.with_suffix(local_gz.suffix + '.part')
    proc = subprocess.Popen(
        ['adb', '-s', serial, 'exec-out', f'su -c "dd if={device_path} bs=4096 2>/dev/null"'],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    try:
        with gzip.open(tmp, 'wb', compresslevel=1) as gz:
            assert proc.stdout is not None
            shutil.copyfileobj(proc.stdout, gz, length=1 << 20)
        _, stderr = proc.communicate(timeout=300)
        if proc.returncode != 0 or tmp.stat().st_size < 1024:
            raise SystemExit(f'failed to read {device_path}: {stderr.decode(errors="replace").strip()}')
        os.replace(tmp, local_gz)
    except Exception:
        proc.kill()
        if tmp.exists():
            tmp.unlink()
        raise


def pull_firmware(serial: str, out_dir: Path, skip_partitions: bool = False) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / 'camera').mkdir(exist_ok=True)
    export_wifi_mac(serial, out_dir / 'wifi-mac.txt')

    entries = {}
    for remote, rel in (*GPU_FILES, *IRIS_FILES, *CAMERA_FILES):
        target = out_dir / rel
        adb_pull_root_file(serial, remote, target)
        entries[rel] = {'source': remote, 'bytes': target.stat().st_size, 'sha256': file_sha256(target)}
        print(f'assemble-songyuan: pulled {rel} ({entries[rel]["bytes"]} bytes)', flush=True)

    if not skip_partitions:
        for dev_path, rel in PARTITIONS:
            target = out_dir / rel
            adb_pull_partition_gz(serial, dev_path, target)
            entries[rel] = {'source': dev_path, 'bytes': target.stat().st_size, 'sha256': file_sha256(target)}
            print(f'assemble-songyuan: pulled {rel} ({entries[rel]["bytes"]} bytes)', flush=True)

    manifest = {
        'board': 'songyuan',
        'soc': 'SM8850',
        'gpu': 'gen80200',
        'vpu': 'vpu40_2v',
        'wifi_mac_file': 'wifi-mac.txt',
        'files': entries,
    }
    (out_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return manifest


def validate_firmware_dir(fw_dir: Path, require_partitions: bool = True) -> dict:
    required = [rel for _, rel in (*GPU_FILES, *IRIS_FILES, *CAMERA_FILES)]
    if require_partitions:
        required += [rel for _, rel in PARTITIONS]
    missing = [rel for rel in required if not (fw_dir / rel).is_file() or (fw_dir / rel).stat().st_size == 0]
    if missing:
        raise SystemExit('missing songyuan firmware files: ' + ', '.join(missing))
    return {rel: {'bytes': (fw_dir / rel).stat().st_size, 'sha256': file_sha256(fw_dir / rel)} for rel in required}


def build_image(args) -> dict:
    from wifi_mac import read_factory_mac

    try:
        read_factory_mac(args.wifi_mac_file)
    except ValueError:
        raise SystemExit('cannot read one valid factory address from --wifi-mac-file') from None

    fw_summary = validate_firmware_dir(args.fw, require_partitions=not args.skip_partitions)
    stage0 = args.stage0.resolve()
    manifest = json.loads((stage0 / 'manifest.json').read_text())
    for name in ('boot.apfs', 'helper.apfs'):
        p = stage0 / name
        if file_sha256(p) != manifest['artifacts'][name]['sha256']:
            raise SystemExit(f'{p}: SHA-256 differs from stage0 manifest')

    cmdline = (
        'bootcpu=7 cpus=8 ufs=2 ufs_native=0 fb_hz=120 fb_ca_hz=120 fb_beat=0 '
        'songyuan_dpu_probe=1 songyuan_scanout_fence=1 songyuan_buttons=1 '
        'touch_irq_idle=1 root_apfs=ufs_root_os launchd_unsecure_cache=1 '
        'songyuan_poster_recover=1 songyuantouch=1 touch_gpio=1 '
        'songyuan_persistent_data=1 adreno=14 adreno_return=1 metal=1 metal_native=1'
    )
    if args.native_scanout:
        cmdline += ' songyuan_scanout=1'
    if args.budget:
        cmdline += f' loader_return_after={args.budget}'

    args.output.mkdir(parents=True, exist_ok=True)
    payload_out = args.output / 'payload-songyuan.bin'
    cmd = [
        sys.executable, str(KERNEL_REPO / 'xnuloader/mkpayload.py'),
        '-o', str(payload_out),
        f'kernel={args.kernel.resolve()}',
        f'rdimage={(stage0 / "boot.apfs").resolve()}',
        f'ramdisk={(stage0 / "helper.apfs").resolve()}',
        '--identity', 'v54',
        '--exact-cmd', cmdline + ' wifi_mac=@factory',
        '--cmdline', cmdline,
        '--wifi-mac-file', str(args.wifi_mac_file.resolve()),
    ]
    with tempfile.TemporaryDirectory(dir=args.output) as private:
        staged = Path(private) / payload_out.name
        cmd[cmd.index(str(payload_out))] = str(staged)
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
        staged.chmod(0o600)
        os.replace(staged, payload_out)

    result = {
        'board': 'songyuan',
        'identity': 'v54',
        'wifi_mac_embedded': True,
        'payload': {'path': payload_out.name, 'bytes': payload_out.stat().st_size, 'sha256': file_sha256(payload_out)},
        'firmware': fw_summary,
    }
    if args.loader_shell is not None:
        reseal = KERNEL_REPO / 'tools/reseal-loader-img.py'
        if not reseal.is_file():
            raise SystemExit(f'{reseal}: missing reseal-loader-img.py')
        boot_out = args.output / 'boot-ios.img'
        with tempfile.TemporaryDirectory(dir=args.output) as private:
            staged_boot = Path(private) / boot_out.name
            subprocess.run([sys.executable, str(reseal), str(args.loader_shell.resolve()),
                            str(payload_out), '-o', str(staged_boot)], check=True, stdout=subprocess.DEVNULL)
            staged_boot.chmod(0o600)
            os.replace(staged_boot, boot_out)
        result['boot_image'] = {'path': boot_out.name, 'bytes': boot_out.stat().st_size, 'sha256': file_sha256(boot_out)}

    (args.output / 'build-manifest.json').write_text(json.dumps(result, indent=2) + '\n')
    print(f'assemble-songyuan: built {payload_out} ({result["payload"]["bytes"]} bytes, mode 0600)', flush=True)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)

    p_mac = sub.add_parser('wifi-mac', help='read permanent wlan0 MAC from connected Android phone')
    p_mac.add_argument('--serial', required=True)
    p_mac.add_argument('-o', '--output', type=Path, required=True)

    p_pull = sub.add_parser('pull-fw', help='pull all songyuan firmware and wlan0 MAC from Android')
    p_pull.add_argument('--serial', required=True)
    p_pull.add_argument('-o', '--output', type=Path, required=True)
    p_pull.add_argument('--skip-partitions', action='store_true', help='skip modem_a/bluetooth_a dd dumps')

    p_build = sub.add_parser('build', help='assemble device-specific songyuan payload (and optional boot-ios.img)')
    p_build.add_argument('--kernel', type=Path, required=True)
    p_build.add_argument('--stage0', type=Path, required=True)
    p_build.add_argument('--fw', type=Path, required=True)
    p_build.add_argument('--wifi-mac-file', type=Path, required=True)
    p_build.add_argument('--loader-shell', type=Path)
    p_build.add_argument('--native-scanout', action='store_true')
    p_build.add_argument('--skip-partitions', action='store_true')
    p_build.add_argument('--budget', type=int, default=0)
    p_build.add_argument('-o', '--output', type=Path, required=True)

    args = parser.parse_args()
    if args.command == 'wifi-mac':
        export_wifi_mac(args.serial, args.output)
    elif args.command == 'pull-fw':
        pull_firmware(args.serial, args.output, skip_partitions=args.skip_partitions)
    elif args.command == 'build':
        build_image(args)


if __name__ == '__main__':
    main()
