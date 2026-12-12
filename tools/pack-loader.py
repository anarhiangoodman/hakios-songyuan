#!/usr/bin/env python3
"""Reuse an already verified songyuan UEFI/176-byte shim; replace only its XNUP loader."""
import argparse, gzip, hashlib, json, struct, zlib
from pathlib import Path

def pack(reference, loader, output, stage="usb-readonly-1", persistent_data=False,separate_disks=False):
    if separate_disks and not persistent_data:raise ValueError('separate disks require persistent Data declaration')
    if persistent_data and stage!="runtime-ready":raise ValueError("persistent Data requires runtime loader")
    if stage not in ("usb-readonly-1","runtime-ready"): raise ValueError("unsupported loader stage")
    if reference.stat().st_size>50<<20 or loader.stat().st_size>16<<20: raise ValueError('stage1 input exceeds bounded size')
    b=reference.read_bytes()
    if b[:8]!=b'ANDROID!' or struct.unpack_from('<I',b,40)[0]!=4: raise ValueError('requires Android boot header v4')
    signature_size=struct.unpack_from('<I',b,1580)[0]
    old_kernel,old_ramdisk=struct.unpack_from('<II',b,8)
    signature_at=4096+((old_kernel+4095)//4096+(old_ramdisk+4095)//4096)*4096
    if signature_size and (len(b)<signature_at+signature_size or any(b[signature_at:signature_at+signature_size])):
        raise ValueError('nonempty boot signatures require explicit resigning')
    ks=struct.unpack_from('<I',b,8)[0];z=zlib.decompressobj(31);raw=z.decompress(b[4096:4096+ks]);dtb=z.unused_data
    if raw[56:60]!=b'ARMd' or struct.unpack_from('<Q',raw,8)[0]!=0xc6900000: raise ValueError('not a verified songyuan shim')
    if len(dtb)<8 or dtb[:4]!=b'\xd0\x0d\xfe\xed' or struct.unpack_from('>I',dtb,4)[0]!=len(dtb): raise ValueError('invalid trailing DTB')
    at=176+0x300000
    if raw[at:at+4]!=b'XNUP' or struct.unpack_from('<Q',raw,16)[0]!=len(raw): raise ValueError('unexpected shim/FD/payload layout')
    efi=loader.read_bytes()
    if efi[:2]!=b'MZ': raise ValueError('not an EFI PE image')
    body=struct.pack('<16sII',b'loader.efi',len(efi),0)+efi+b'\0'*(-len(efi)%16)
    body+=struct.pack('<16sII',b'usb',2,0)+b'1\0'+b'\0'*14+b'\0'*24
    payload=b'XNUP'+struct.pack('<I',len(body))+body
    new=bytearray(raw[:at]+payload);new+=b'\0'*(-len(new)%16);struct.pack_into('<Q',new,16,len(new))
    kernel=gzip.compress(new,mtime=0)+dtb;header=bytearray(b[:4096]);struct.pack_into('<I',header,8,len(kernel))
    tail=b[4096+(ks+4095)//4096*4096:]
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_bytes(header+kernel+b'\0'*(-len(kernel)%4096)+tail)
    check=zlib.decompressobj(31).decompress(kernel)
    assert check[at:at+len(payload)]==payload
    report={'stage':stage,'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'bytes':output.stat().st_size,
            'loader_sha256':hashlib.sha256(efi).hexdigest(),'firmware_sha256':hashlib.sha256(raw[176:at]).hexdigest(),
            'kernel_boot_enabled':stage=='runtime-ready','storage_writes_enabled':persistent_data,'data_window':{'offset':0 if separate_disks else 16<<30,'bytes':32<<30 if separate_disks else 16<<30} if persistent_data else None,'separate_disks':separate_disks,'hardware_tested':False}
    output.with_suffix('.json').write_text(json.dumps(report,indent=2)+'\n');return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ['reference','loader','output']:p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--stage',choices=['usb-readonly-1','runtime-ready'],default='usb-readonly-1')
    p.add_argument('--separate-disks',action='store_true')
    p.add_argument('--persistent-data',action='store_true')
    a=p.parse_args();print(json.dumps(pack(a.reference,a.loader,a.output,a.stage,a.persistent_data,a.separate_disks),indent=2))
