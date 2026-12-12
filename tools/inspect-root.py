#!/usr/bin/env python3
"""Read-only validation of the existing unixnu partition; never writes device storage."""
import argparse, hashlib, json, struct
from pathlib import Path
from transport import Device

def parse(data, capacity):
    if len(data)!=4096 or data[:8]!=b'SHNGROOT': raise ValueError('not a SHNGROOT manifest')
    version,count,total=struct.unpack_from('<IIQ',data,8)
    if version!=2 or count!=4 or total>capacity or total<1048576: raise ValueError('unsupported layout')
    if hashlib.sha256(data[:4064]).digest()!=data[4064:]: raise ValueError('manifest digest mismatch')
    entries=[]
    for i in range(count):
        raw,offset,size,bs,flags,digest=struct.unpack_from('<32sQQII32s',data,24+128*i)
        if b'\0' not in raw: raise ValueError('unterminated name')
        name=raw.split(b'\0',1)[0].decode('ascii')
        if not name or any(x['name']==name for x in entries): raise ValueError('duplicate or empty name')
        if offset<1048576 or offset%1048576 or not size or offset>total or size>total-offset: raise ValueError('entry out of bounds')
        if (bs,flags) not in [(512,1),(4096,3)]: raise ValueError('unsupported block type')
        if flags==1 and (size<4096 or size%512): raise ValueError('bad window size')
        if any(offset<x['offset']+x['size'] and x['offset']<offset+size for x in entries): raise ValueError('overlapping entries')
        entries.append(dict(name=name,offset=offset,size=size,block_size=bs,flags=flags,sha256=digest.hex()))
    expected={'OS':1,'SystemOS':1,'OS.vroot':3,'SystemOS.vroot':3}
    if {x['name']:x['flags'] for x in entries}!=expected: raise ValueError('unexpected root entries')
    return {'format':'SHNGROOT v2','image_bytes':total,'partition_bytes':capacity,'manifest_sha256':data[4064:].hex(),'entries':entries}

def inspect(device):
    target=device.adb('shell','getprop','ro.product.device').strip()
    if target!='songyuan': raise RuntimeError('Android device is not songyuan')
    layout=device.adb('shell',"su -c 'if [ -b /dev/block/by-name/darwin ]; then echo split; else echo unixnu; fi'").strip()
    node='/dev/block/by-name/darwin' if layout=='split' else '/dev/block/by-name/unixnu'
    capacity=int(device.adb('shell',"su -c 'blockdev --getsize64 "+node+"'").strip())
    if capacity!=(16<<30 if layout=='split' else 32<<30): raise ValueError('unexpected system partition capacity')
    data=device.adb('exec-out','su','-c','dd if='+node+' bs=4096 count=1 2>/dev/null',binary=True)
    report=parse(data,capacity)
    for entry in report['entries']:
        if entry['flags']!=1: continue
        block=device.adb('exec-out','su','-c',f"dd if={node} bs=4096 skip={entry['offset']//4096} count=1 2>/dev/null",binary=True)
        if len(block)!=4096 or block[32:36]!=b'NXSB': raise ValueError(entry['name']+' is not an APFS window')
        entry['first_block_apfs']=True
    if layout=='split':
        data_bytes=int(device.adb('shell',"su -c 'blockdev --getsize64 /dev/block/by-name/darwin_var'").strip())
        hdr=device.adb('exec-out','su','-c','dd if=/dev/block/by-name/darwin_var bs=4096 count=1 2>/dev/null',binary=True)
        if data_bytes!=32<<30 or len(hdr)!=4096 or hdr[32:36]!=b'NXSB' or struct.unpack_from('<IQ',hdr,36)!=(4096,8388608):raise ValueError('invalid separate Data geometry')
        report['layout']='darwin16-darwin_var32';report['data_partition_bytes']=data_bytes
    report['writes_performed']=False
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.parent.mkdir(parents=True,exist_ok=True)
    result=inspect(Device(a.output.parent));a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
