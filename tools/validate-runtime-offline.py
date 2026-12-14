#!/usr/bin/env python3
"""Read candidate APFS/payload artifacts and check the post-pivot boot contract, without device access."""
import argparse,hashlib,importlib,json,plistlib,struct,sys
from pathlib import Path

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
    return h.hexdigest()

def validate(userland,stage0,payload=None):
    sys.path.insert(0,str(userland/'tools/apfs'))
    apfs=importlib.import_module('apfs')
    manifest=json.loads((stage0/'manifest.json').read_text())
    if manifest['persistent_data'] or manifest['root_rewritten']:raise ValueError('requires RAM-only stage0')
    report={'device_access':False,'hardware_verified':False,'images':{},'post_pivot_mountpoint':False}
    volumes={}
    for name in ['boot.apfs','helper.apfs']:
        path=stage0/name
        if path.stat().st_size>32<<20:raise ValueError('unexpected APFS size')
        if sha(path)!=manifest['artifacts'][name]['sha256']:raise ValueError('APFS digest mismatch: '+name)
        container=apfs.Container(str(path));volume=apfs.pick_volume(container,None);volumes[name]=volume
        report['images'][name]={'sha256':sha(path),'bytes':path.stat().st_size}
    boot,aux=volumes['boot.apfs'],volumes['helper.apfs']
    def require(volume,path,kind):
        entry=volume.lookup(path)
        if entry is None or entry[1]!=kind:raise ValueError('missing or wrong object type: '+path)
        return volume.inode(entry[0])
    # A pivot moves the entire md0 root to /private/preboot. Its root-relative
    # Cryptexes/OS becomes the mountpoint; md0/private/preboot/... does not.
    for path in ['/Cryptexes','/Cryptexes/OS','/Cryptexes/App','/annibale','/flash','/dev','/System/Library/xpc']:
        require(boot,path,4)
    report['post_pivot_mountpoint']=True
    binaries=[('boot','/sbin/launchd'),('helper','/sbin/init'),('helper','/bin/annsh'),('helper','/bin/input26-service'),('helper','/lib/libannibale-sb26.dylib')]
    for which,path in binaries:
        inode=require(boot if which=='boot' else aux,path,8);data=inode.contents()
        if data[:4]!=b'\xcf\xfa\xed\xfe' or struct.unpack_from('<I',data,4)[0]!=0x100000c:raise ValueError('not ARM64 Mach-O: '+path)
        if not inode.mode&0o111:raise ValueError('not executable: '+path)
    def read(path):return require(aux,path,8).contents()
    for name,fid,kind in aux.dir_entries(aux.lookup('/LaunchDaemons')[0]):
        if kind==8 and name.endswith('.plist') and aux.inode(fid).mode&0o022:
            raise ValueError('launchd plist is writable by group/other: '+name)
    cache=plistlib.loads(read('/xpc/launchd.plist'))['LaunchDaemons']
    for name in ['com.songyuan.annsh','com.annibale.input26','com.apple.SpringBoard','com.apple.backboardd']:
        matching=[entry for entry in cache.values() if entry.get('Label')==name]
        if len(matching)!=1:raise ValueError('launchd job missing or duplicated: '+name)
    shell=next(entry for entry in cache.values() if entry.get('Label')=='com.songyuan.annsh')
    if shell['ProgramArguments']!=['/annibale/bin/annsh']:raise ValueError('annsh path mismatch')
    expected_rc=b'/annibale/bin/metal-smoke\nexec /sbin/launchd.ios' if manifest.get('metal') else b'exec /sbin/launchd.ios'
    if read('/etc/rc').strip()!=expected_rc:raise ValueError('unexpected launchd entry')
    for name,digest in manifest.get('metal',{}).items():
        if hashlib.sha256(read('/'+name)).hexdigest()!=digest:raise ValueError('Metal component digest mismatch')
    for name,digest in manifest.get('display_diagnostics',{}).items():
        if hashlib.sha256(read('/'+name)).hexdigest()!=digest:raise ValueError('diagnostic hash mismatch')
    if b'/annibale/lib/libannibale-sb26.dylib' not in read('/etc/inject.conf'):raise ValueError('missing inject configuration')
    if poster_metal:=manifest.get('poster_metal'):
        library=poster_metal['path']
        if hashlib.sha256(read('/'+library)).hexdigest()!=poster_metal['sha256']:
            raise ValueError('wallpaper Metal registration library differs from manifest')
        lines=[line.split() for line in read('/etc/inject.conf').decode().splitlines()]
        matches=[line for line in lines if line[:1]==['/annibale/'+library]]
        if len(matches)!=1 or matches[0][1:].count('MercuryPosterExtension')!=1:
            raise ValueError('missing MercuryPosterExtension Metal registration')
        report['poster_metal']=True
    if wallpaper_services := manifest.get('wallpaper_services'):
        expected_services = {'com.apple.duetexpertd': 'com.apple.duet.expertcenter',
                             'com.apple.mobileassetd': 'com.apple.mobileassetd.v2'}
        if wallpaper_services != expected_services:
            raise ValueError('wallpaper services must be restored as a pair')
        for label, service in expected_services.items():
            job = plistlib.loads(read('/LaunchDaemons/'+label+'.plist'))
            matches = [entry for entry in cache.values() if entry.get('Label') == label]
            program = '/usr/libexec/' + label.removeprefix('com.apple.')
            if (matches != [job] or job.get('ProgramArguments') != [program]
                    or job.get('Program', program) != program or job.get('Disabled')
                    or job.get('MachServices', {}).get(service) is not True
                    or any(key in job for key in ('RunAtLoad', 'KeepAlive', 'LaunchEvents'))):
                raise ValueError('invalid on-demand wallpaper job: '+label)
        report['wallpaper_services'] = sorted(expected_services)
    skeleton=read('/etc/var.skel')
    if not skeleton or len(skeleton)>=131072:raise ValueError('invalid RAM Data skeleton size')
    for path in ['/var/keybags/persona.kb','/var/mobile/Library/Preferences/com.apple.coreanimation.plist']:
        entry=aux.lookup(path)
        if entry is not None:plistlib.loads(aux.inode(entry[0]).contents())
    report['launchd_jobs']=len(cache);report['ram_data_skeleton_bytes']=len(skeleton)
    if payload:
        meta=json.loads(payload.with_suffix('.json').read_text())
        if payload.stat().st_size>50<<20 or sha(payload)!=meta['sha256']:raise ValueError('payload size/hash mismatch')
        data=payload.read_bytes()
        if data[:4]!=b'XNUP' or struct.unpack_from('<I',data,4)[0]!=len(data)-8:raise ValueError('invalid XNUP length')
        entries={};at=8;ended=False
        while at+24<=len(data):
            raw,size,reserved=struct.unpack_from('<16sII',data,at);at+=24
            if not raw.strip(b'\0'):
                if size or reserved or at!=len(data):raise ValueError('malformed payload terminator')
                ended=True;break
            name=raw.split(b'\0',1)[0].decode('ascii')
            if name in entries or reserved or size>len(data)-at:raise ValueError('malformed payload entry')
            entries[name]=data[at:at+size];at+=(size+15)&~15
        if not ended:raise ValueError('unterminated payload')
        for label,image in [('rdimage','boot.apfs'),('ramdisk','helper.apfs')]:
            if hashlib.sha256(entries[label]).hexdigest()!=manifest['artifacts'][image]['sha256']:raise ValueError('embedded APFS does not match manifest')
        for name,component in meta['components'].items():
            if name not in entries or len(entries[name])!=component['bytes'] or hashlib.sha256(entries[name]).hexdigest()!=component['sha256']:
                raise ValueError('payload component mismatch: '+name)
        if entries.get('identity')!=b'v54\0':raise ValueError('wrong system resource identity')
        text=entries['cmdline'].rstrip(b'\0').decode()
        if text!=meta['cmdline']:raise ValueError('payload boot arguments differ from manifest')
        cmd=text.split()
        persistent='songyuan_persistent_data=1' in cmd
        if meta.get('storage_writes_enabled') is not persistent:raise ValueError('write policy differs from boot arguments')
        if persistent and (not manifest.get('persistent_data_capable') or meta.get('data_window')!=({'offset':0,'bytes':32<<30} if meta.get('separate_disks') else {'offset':16<<30,'bytes':16<<30})):raise ValueError('invalid persistent Data contract')
        if not meta['budget_seconds'] and any(t.startswith('loader_return_after=') for t in cmd):raise ValueError('live payload contains return timer')
        probe=meta.get('native_scanout_probe',False)
        if [t for t in cmd if t.startswith(('songyuan_dpu_probe=','songyuan_scanout_fence='))]!=(['songyuan_dpu_probe=1','songyuan_scanout_fence=1'] if probe else []):raise ValueError('native scanout probe differs from manifest')
        prewarm=meta.get('poster_prewarm',False)
        if [t for t in cmd if t.startswith('songyuan_poster_prewarm=')]!=(['songyuan_poster_prewarm=1'] if prewarm else []) or (prewarm and (not manifest.get('poster_prewarm_capable') or meta.get('poster_recovery'))):
            raise ValueError('poster prewarm differs from helper/manifest')
        recovery=meta.get('poster_recovery',False)
        if [t for t in cmd if t.startswith('songyuan_poster_recover=')]!=(['songyuan_poster_recover=1'] if recovery else []) or (recovery and not manifest.get('poster_recovery_capable')):raise ValueError('poster recovery differs from helper/manifest')
        if 'display_hz' in meta:
            hz=meta['display_hz']
            if hz not in (60,120,185) or [t for t in cmd if t.startswith(('fb_hz=','fb_ca_hz='))]!=[f'fb_hz={hz}',f'fb_ca_hz={hz}']:raise ValueError('display pacing differs from manifest')
        beat=[token for token in cmd if token.startswith('fb_beat=')]
        if beat!=(['fb_beat=0'] if meta.get('frame_pacing_immediate') else []):
            raise ValueError('immediate frame pacing differs from manifest')
        perf=meta.get('gpu_perf')
        votes=[token for token in cmd if token.startswith('gpu_perf=')]
        if perf is None:
            if votes:raise ValueError('unexpected fixed GPU OPP')
        elif perf not in (3,5,10) or 'adreno=14' not in cmd or votes!=[f'gpu_perf={perf}']:
            raise ValueError('fixed GPU OPP differs from manifest')
        cpus=meta.get('cpus',1)
        if cpus not in (1,8) or [t for t in cmd if t.startswith('cpus=')]!=[f'cpus={cpus}']:raise ValueError('CPU arguments differ from declared count')
        required=['bootcpu=7',f'cpus={cpus}','ufs=2','ufs_native=0','root_apfs=ufs_root_os']
        if meta['budget_seconds']:required.append('loader_return_after='+str(meta['budget_seconds']))
        for token in required:
            if token not in cmd:raise ValueError('missing boot contract: '+token)
        if any(token.startswith(('adreno8=','touchscreen=','pcie=')) for token in cmd):raise ValueError('unverified peripheral enabled')
        if [t for t in cmd if t.startswith('touch_irq_idle=')]!=(['touch_irq_idle=1'] if meta.get('touch_irq_idle',False) else []):raise ValueError('touch idle differs from manifest')
        if [t for t in cmd if t.startswith('songyuan_buttons=')]!=(['songyuan_buttons=1'] if meta.get('buttons_enabled',False) else []):raise ValueError('button arguments differ from manifest')
        if 'verbose_boot' in meta and ('-enable_kprintf_spam' in cmd)!=meta['verbose_boot']:raise ValueError('verbose boot differs from manifest')
        touches=[token for token in cmd if token.startswith('songyuantouch=')]
        enabled=meta.get('touch_enabled',False)
        if touches!=(['songyuantouch=1'] if enabled else []):raise ValueError('touch arguments differ from manifest')
        if enabled and manifest.get('touch',{}).get('sha256')!='82b0644bd7e79a055c0e8895040cf9784ce45305d8500149ff24aab167acb375':raise ValueError('unverified touch firmware')
        gpu=[token for token in cmd if token.startswith(('gpu=', 'adreno=', 'adreno_keep=', 'adreno_return='))]
        expected={'read-only-l1':['adreno=1','adreno_return=1'],'cx-power-l2':['adreno=2','adreno_return=1'],'registers-l3':['adreno=3','adreno_return=1'],'smmu-l4':['adreno=4','adreno_return=1'],'gmu-l5':['adreno=5','adreno_return=1'],'gmu-l6':['adreno=6','adreno_return=1'],'gmu-l7':['adreno=7','adreno_return=1'],'gmu-l8':['adreno=8','adreno_return=1'],'gmu-l9':['adreno=9','adreno_return=1'],'gmu-l10':['adreno=10','adreno_return=1'],'gmu-l11':['adreno=11','adreno_return=1'],'gmu-l12':['adreno=12','adreno_return=1'],'gmu-l13':['adreno=13','adreno_return=1'],'gmu-l14':['adreno=14','adreno_return=1'],None:[]}.get(meta.get('gpu_probe'))
        if gpu!=expected:raise ValueError('GPU arguments differ from declared read-only probe')
        metals=[token for token in cmd if token.startswith(('metal=','metal_native='))]
        if metals!=(['metal=1','metal_native=1'] if manifest.get('metal') else []):raise ValueError('Metal arguments differ from helper')
        report['payload_sha256']=sha(payload);report['payload_entries']=sorted(entries)
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ['userland','stage0','output']:p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--payload',type=Path);a=p.parse_args()
    result=validate(a.userland.resolve(),a.stage0.resolve(),a.payload.resolve() if a.payload else None)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
