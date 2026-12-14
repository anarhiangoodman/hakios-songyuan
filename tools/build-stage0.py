#!/usr/bin/env python3
"""Build a RAM-only SHNGROOT boot volume and helper volume from pinned, patched userland."""
import argparse,hashlib,json,os,plistlib,shutil,stat,subprocess
from pathlib import Path

def install_poster_registration(src, aux):
    binary = aux/'bin/songyuan-ls-register'
    source = src/'userland/src/apps/songyuan_ls_register.m'
    subprocess.run(['xcrun', '--sdk', 'iphoneos', 'clang', '-arch', 'arm64e',
                    '-miphoneos-version-min=26.0', '-Os', '-fno-objc-arc',
                    '-framework', 'Foundation', source, '-o', binary], check=True)
    subprocess.run(['codesign', '-f', '-s', '-', binary], check=True)
    jobs = aux/'etc/rc.jobs'
    command = '/annibale/bin/songyuan-ls-register'
    contents = jobs.read_text()
    if command not in contents.splitlines():
        jobs.write_text(contents.rstrip('\n') + '\n' + command + '\n')
    return hashlib.sha256(binary.read_bytes()).hexdigest()

def include_gradient_poster(osroot, cache_path):
    bundle = '/Applications/GradientPoster.app/Extensions/GradientPosterExtension.appex'
    root = osroot / bundle.lstrip('/')
    info = plistlib.loads((root / 'Info.plist').read_bytes())
    executable = 'GradientPosterExtension'
    if (info.get('CFBundleIdentifier') != 'com.apple.GradientPoster.GradientPosterExtension'
            or info.get('CFBundleExecutable') != executable
            or info.get('EXAppExtensionAttributes', {}).get('EXExtensionPointIdentifier') != 'com.apple.posterkit.provider'
            or not (root / executable).is_file()):
        raise ValueError('unexpected stock GradientPoster bundle')
    cache = plistlib.loads(cache_path.read_bytes())
    entry = {'_executablePath': bundle + '/' + executable, '_infoPlist': info}
    extensions = cache['AppExtensions']
    if bundle in extensions and extensions[bundle] != entry:
        raise ValueError('conflicting GradientPoster launch cache entry')
    if bundle not in extensions:
        extensions[bundle] = entry
        cache_path.write_bytes(plistlib.dumps(cache, fmt=plistlib.FMT_BINARY))

def build(src,kernel,osroot,out,poster_registration=False):
    version=plistlib.loads((osroot/'System/Library/CoreServices/SystemVersion.plist').read_bytes())
    if version.get('ProductBuildVersion')!='23G90':raise ValueError('requires stock iOS 26.6.2 / 23G90 resources')
    if out.exists():raise ValueError('choose a new output directory')
    out.mkdir(parents=True);boot=out/'boot';aux=out/'helper';obj=out/'obj';obj.mkdir()
    for d in ['sbin','annibale','dev','flash','private/preboot/Cryptexes/OS','private/preboot/Cryptexes/App','Cryptexes/OS','Cryptexes/App','System/Library/xpc']:(boot/d).mkdir(parents=True,exist_ok=True)
    for d in ['sbin','bin','etc','empty','xpc','LaunchDaemons','lib','var','Cryptexes/OS','Cryptexes/App']:(aux/d).mkdir(parents=True,exist_ok=True)
    def run(args,cwd=None):subprocess.run([str(x) for x in args],cwd=cwd,check=True)
    cc=['xcrun','--sdk','iphoneos','clang','-arch','arm64','-Os','-static','-nostdlib','-ffreestanding','-fno-stack-protector','-fno-builtin','-DSONGYUAN_PORT','-I'+str(src/'userland/libmini')]
    for name in ['mini.c','start.S']:run(cc+['-c',src/'userland/libmini'/name,'-o',obj/(name+'.o')])
    for name,dest in [('stage0',boot/'sbin/launchd'),('init',aux/'sbin/init')]:
        run(cc+['-Wl,-e,_start','-Wl,-pagezero_size,0x100000000',src/f'userland/src/boot/{name}.c',obj/'mini.c.o',obj/'start.S.o','-o',dest])
        run(['codesign','-f','-s','-',dest])
    for name in ['annsh','input26-service','libannibale-sb26.dylib']:
        run(['python3',src/'userland/compile_targets.py','--drv-dir',kernel/'tools/userland-driver','--target',name],cwd=src/'userland')
        shutil.copy2(src/'userland/obj'/name,aux/('lib' if name.endswith('.dylib') else 'bin')/name)
    jobs=['com.apple.notifyd','com.apple.cfprefsd.xpc.daemon','com.apple.cfprefsd.xpc.daemon.system','com.apple.logd','com.apple.syslogd','com.apple.distnoted.xpc.daemon','com.apple.fseventsd','com.apple.containermanagerd','com.apple.containermanagerd.system','com.apple.runningboardd','com.apple.backboardd','com.apple.mobile.usermanagerd','com.apple.mobilegestalt.xpc','com.apple.lsd','com.apple.powerd','com.apple.iconservices.iconservicesagent','com.apple.pluginkit.pkd','com.apple.SpringBoard','com.apple.systemstatusd','com.apple.fontservicesd','com.apple.dmd']
    run(['python3',src/'userland/mkjobs.py','--rest',osroot,aux/'LaunchDaemons',*jobs])
    for name in ['com.annibale.demo.plist','com.annibale.input26.plist']:shutil.copy2(src/'userland'/name,aux/'LaunchDaemons'/name)
    (aux/'LaunchDaemons/com.songyuan.annsh.plist').write_bytes(plistlib.dumps({'Label':'com.songyuan.annsh','ProgramArguments':['/annibale/bin/annsh'],'RunAtLoad':True,'KeepAlive':True,'StandardOutPath':'/dev/console','StandardErrorPath':'/dev/console'}))
    # git archive/copy2 can preserve group-writable source modes. launchd
    # definitions must never inherit those modes into the boot volume.
    for plist in (aux/'LaunchDaemons').glob('*.plist'):plist.chmod(0o644)
    run(['python3',src/'userland/mkcache.py',osroot/'System/Library/xpc/launchd.plist',aux/'LaunchDaemons',aux/'xpc/launchd.plist'])
    (aux/'etc/rc').write_text('exec /sbin/launchd.ios\n');(aux/'etc/rc.jobs').write_text('# No synthetic input or hardware probes.\n')
    (aux/'etc/inject.conf').write_text('/annibale/lib/libannibale-sb26.dylib SpringBoard PosterBoard MercuryPosterExtension GradientPosterExtension EmojiPosterExtension PridePosterExtension KaleidoscopePoster PhotosPosterProvider WeatherPoster CollectionsPoster UnityPoster AegirPoster WidgetRenderer_Default SharingUIService Preferences lsd runningboardd extensionkitservice\n')
    # The source is the extracted stock OS template, never a device's personal Data.
    lines=[]
    for directory,dirs,files in os.walk(osroot/'private/var',followlinks=False):
        dirs[:]=sorted(d for d in dirs if d!='staged_system_apps')
        for name in sorted(dirs+files):
            path=Path(directory)/name;rel=path.relative_to(osroot);st=path.lstat();target='/'+str(rel)
            mobile='/mobile' in target;uid=gid=501 if mobile else 0
            if target=='/private/var/Keychains':uid=64;gid=0
            elif target.startswith('/private/var/installd'):uid=gid=33
            elif target.startswith('/private/var/wireless'):uid=gid=25
            elif target.startswith('/private/var/db/diagnostics') or target.startswith('/private/var/db/uuidtext'):uid=gid=272
            elif target.startswith('/private/var/db/analyticsd'):uid=gid=263
            if stat.S_ISDIR(st.st_mode):lines.append(f'd\t{stat.S_IMODE(st.st_mode):o}\t{uid}\t{gid}\t{target}')
            elif stat.S_ISLNK(st.st_mode):lines.append(f'l\t{os.readlink(path)}\t{target}')
            elif stat.S_ISREG(st.st_mode) and st.st_size<=1<<20:
                dest=aux/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,dest)
                lines.append(f'f\t{stat.S_IMODE(st.st_mode):o}\t{uid}\t{gid}\t{target}\t/{rel}')
    # Parents precede children, including a few runtime-only directories.
    for name in ['db/diagnostics','db/diagnostics/timesync','db/uuidtext','mobile/tmp','run','tmp']:
        path='/private/var/'+name
        if not any(line.split('\t')[4:5]==[path] for line in lines):lines.append(f'd\t755\t{501 if name.startswith("mobile/") else 0}\t{501 if name.startswith("mobile/") else 0}\t{path}')
    # Match upstream's empty persona manifest for a fresh RAM Data volume.
    existing={line.split('\t')[4] for line in lines if len(line.split('\t'))>=5}
    for raw in (src/'userland/var.skel.extra').read_text().splitlines():
        raw=raw.strip()
        if not raw or raw.startswith('#') or not raw.startswith('d\t'):continue
        parts=raw.split('\t')
        if len(parts)>=5 and parts[4] not in existing:
            lines.append(raw);existing.add(parts[4])
    persona=aux/'var/keybags/persona.kb';persona.parent.mkdir(parents=True,exist_ok=True)
    persona.write_bytes(plistlib.dumps({'UsePersonaManifestVersion':1,'UsePersonaGenerationID':1,'UserPersonaDictionary':{}},fmt=plistlib.FMT_BINARY))
    lines=[line for line in lines if '/private/var/keybags' not in line.split('\t')[4:5] and '/private/var/keybags/persona.kb' not in line.split('\t')[4:5]]
    lines+=['d\t700\t0\t0\t/private/var/keybags','f\t600\t0\t0\t/private/var/keybags/persona.kb\t/var/keybags/persona.kb']
    ca=aux/'var/mobile/Library/Preferences/com.apple.coreanimation.plist';ca.parent.mkdir(parents=True,exist_ok=True)
    ca.write_bytes(plistlib.dumps({'CAEnableMedina':False},fmt=plistlib.FMT_BINARY))
    lines.append('f\t644\t501\t501\t/private/var/mobile/Library/Preferences/com.apple.coreanimation.plist\t/var/mobile/Library/Preferences/com.apple.coreanimation.plist')
    text='\n'.join(lines)+'\n'
    if len(text.encode())>=131072:raise ValueError('var.skel exceeds init bounded parser')
    (aux/'etc/var.skel').write_text(text)
    registration_hash = None
    if poster_registration:
        include_gradient_poster(osroot, aux/'xpc/launchd.plist')
        registration_hash = install_poster_registration(src, aux)
    artifacts={}
    for label,tree in [('boot',boot),('helper',aux)]:
        image=out/(label+'.apfs');run(['python3',src/'tools/apfs/mkapfs.py','-z','-o',image,'Songyuan='+str(tree)])
        if image.stat().st_size>32<<20:raise ValueError('RAM stage0 volume exceeds budget')
        artifacts[image.name]={'bytes':image.stat().st_size,'sha256':hashlib.sha256(image.read_bytes()).hexdigest()}
    report={'target':'songyuan','stage':'root-userland-candidate','os_build':version['ProductBuildVersion'],'artifacts':artifacts,'hardware_tested':False,'persistent_data':False,'persistent_data_capable':True,'root_rewritten':False}
    if registration_hash:
        report['poster_registration'] = {'bin/songyuan-ls-register': registration_hash}
    (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['userland','kernel','os-root','out']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--poster-registration', action='store_true',
                   help='Build and schedule the 23G90 wallpaper provider registration helper')
    a=p.parse_args();print(json.dumps(build(a.userland.resolve(),a.kernel.resolve(),a.os_root.resolve(),a.out.resolve(),a.poster_registration),indent=2))
