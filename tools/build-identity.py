#!/usr/bin/env python3
"""Regenerate the V54 identity table from the user's matching 23G90 iPhone18,2 IPSW."""
import argparse,ctypes,hashlib,json,plistlib,subprocess,zipfile
from pathlib import Path

def generate(ipsw,kernel,report):
 with zipfile.ZipFile(ipsw) as z:
  manifest=plistlib.loads(z.read('BuildManifest.plist'))
  if manifest['ProductBuildVersion']!='23G90' or 'iPhone18,2' not in manifest['SupportedProductTypes']:raise ValueError('requires matching iPhone18,2 23G90 IPSW')
  identity=next(i for i in manifest['BuildIdentities'] if i['Info']['DeviceClass']=='v54ap')
  member=identity['Manifest']['DeviceTree']['Info']['Path'];info=z.getinfo(member)
  if info.file_size>4<<20:raise ValueError('DeviceTree exceeds bounded size')
  im4p=z.read(member)
 def tlv(b,at):
  tag=b[at];n=b[at+1];at+=2
  if n&128:
   count=n&127
   if not 1<=count<=4:raise ValueError('invalid DER length')
   n=int.from_bytes(b[at:at+count],'big');at+=count
  if n>len(b)-at:raise ValueError('truncated DER')
  return tag,b[at:at+n],at+n
 tag,body,_=tlv(im4p,0)
 if tag!=0x30:raise ValueError('not IM4P')
 fields=[];at=0
 while at<len(body):
  tag,value,at=tlv(body,at);fields.append((tag,value))
 if fields[0][1]!=b'IM4P' or fields[1][1]!=b'dtre' or fields[3][0]!=4:raise ValueError('unexpected IM4P component')
 compressed=fields[3][1]
 if not compressed.startswith(b'bvx'):raise ValueError('expected LZFSE DeviceTree')
 lib=ctypes.CDLL('/usr/lib/libcompression.dylib');decode=lib.compression_decode_buffer
 decode.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,ctypes.c_int];decode.restype=ctypes.c_size_t
 source=ctypes.create_string_buffer(compressed);dest=ctypes.create_string_buffer(8<<20)
 n=decode(dest,len(dest),source,len(compressed),None,0x801)
 if not 0<n<len(dest):raise ValueError('DeviceTree decompression failed or exceeded limit')
 report.mkdir(parents=True,exist_ok=True);dt=report/'DeviceTree.v54ap.bin';dt.write_bytes(dest.raw[:n])
 header=kernel/'xnuloader/identity_v54.h'
 with header.open('wb') as f:subprocess.run(['python3',kernel/'xnuloader/mkidentity.py','--prefix','v54_','--buttons','--audio',dt],stdout=f,check=True)
 result={'product':'iPhone18,2','build':'23G90','board':'v54ap','chip_id':identity['ApChipID'],'board_id':identity['ApBoardID'],'im4p_sha256':hashlib.sha256(im4p).hexdigest(),'header_sha256':hashlib.sha256(header.read_bytes()).hexdigest()}
 (report/'identity.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['ipsw','kernel','report']:p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();print(json.dumps(generate(a.ipsw.resolve(),a.kernel.resolve(),a.report.resolve()),indent=2))
