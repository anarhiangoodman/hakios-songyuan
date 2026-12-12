#!/usr/bin/env python3
"""Validate local gen80200 firmware without copying or distributing it."""
import argparse,hashlib,json,struct
from pathlib import Path
EXPECTED={
'gen80200_gmu.bin':(112570,'7e2f9381dbae6ba3eda632e51e07377a90a9549e2e164a033255ab4ecd431ba8'),
'gen80200_sqe.fw':(121172,'1f1c7bae8050a9910902ec42b3d741ff3a68bc21114dea966a502ade2a9b606d'),
'gen80200_aqe.fw':(25880,'ed7916ca84e663d63fa94b0d40cc8c222e362e6cff860c539a8cca30d3721b68'),
'gen80200_zap.mbn':(12288,'35a9f720d9b0335857e87447851d5dd74605c8096be069d138bd611515f036f1')}
def blocks(data):
    offset=0;result=[]
    while offset<len(data):
        if len(data)-offset<16:raise ValueError('truncated GMU header')
        addr,size,kind,value=struct.unpack_from('<4I',data,offset);offset+=16
        if size>len(data)-offset:raise ValueError('truncated GMU block')
        if size:
            tcm=addr<0x4000 or 0x10004000<=addr<0x10008000
            metadata=size<4 and addr==0 and kind in (2,3)
            if tcm and not metadata:
                relative=addr if addr<0x4000 else addr-0x10004000
                if (addr|size)&3 or size>0x4000-relative:raise ValueError('TCM alignment/bounds')
            if not tcm and not (0x4000<=addr and addr+size<=0x1000000):raise ValueError('unmapped GMU block')
        result.append({'address':hex(addr),'bytes':size,'kind':hex(kind)})
        offset+=size
    return result
def check(directory):
    report={'device_access':False,'hardware_verified':False,'files':{}}
    for name,(size,digest) in EXPECTED.items():
        p=directory/name
        if p.stat().st_size!=size:raise ValueError('firmware size mismatch: '+name)
        data=p.read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('firmware digest mismatch: '+name)
        report['files'][name]={'bytes':size,'sha256':digest}
        if name.endswith('_gmu.bin'):report['gmu_blocks']=blocks(data)
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--directory',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    result=check(a.directory);a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n');print('gen80200 firmware hashes and GMU block bounds: PASS')
