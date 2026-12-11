#!/usr/bin/env python3
"""Exercise the compiled loader parser with corrupt and adversarial SHNGROOT layouts."""
import ctypes,hashlib,importlib.util,struct,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class RootParser(unittest.TestCase):
 def test_real_c_parser(self):
  with tempfile.TemporaryDirectory() as temp:
   tmp=Path(temp)
   subprocess.run(['python3',ROOT/'tools/prepare-runtime.py','--out',tmp/'port'],check=True,stdout=subprocess.DEVNULL)
   header=tmp/'port/hackios-xnu-kernel/xnuloader/shngroot.h'
   (tmp/'test.c').write_text('#include "'+str(header)+'"\nint parse(const unsigned char *p,unsigned long long cap) { struct sr_window w[2]; return sr_parse(p,cap,w); }\n')
   subprocess.run(['clang','-shared','-fPIC',tmp/'test.c','-o',tmp/'test.dylib'],check=True)
   lib=ctypes.CDLL(str(tmp/'test.dylib'));lib.parse.argtypes=[ctypes.c_void_p,ctypes.c_ulonglong];lib.parse.restype=ctypes.c_int
   def fixture():
    b=bytearray(4096);struct.pack_into('<8sIIQ',b,0,b'SHNGROOT',2,4,8<<20)
    for i,(name,bs,flags) in enumerate([('OS',512,1),('SystemOS',512,1),('OS.vroot',4096,3),('SystemOS.vroot',4096,3)]):
     struct.pack_into('<32sQQII',b,24+128*i,name.encode(),(i+1)<<20,4096,bs,flags)
    return b
   def parse(b,cap=32<<30,rehash=True):
    if rehash:b[4064:]=hashlib.sha256(b[:4064]).digest()
    return lib.parse(ctypes.create_string_buffer(bytes(b)),cap)
   self.assertEqual(parse(fixture()),1)
   b=fixture();b[24]^=1;self.assertEqual(parse(b),0)
   b=fixture();struct.pack_into('<Q',b,24+128+32,1<<20);self.assertEqual(parse(b),0)
   b=fixture();struct.pack_into('<I',b,24+256+52,1);self.assertEqual(parse(b),0)
   b=fixture();struct.pack_into('<I',b,12,3);self.assertEqual(parse(b),0)
   b=fixture();self.assertEqual(parse(b,4<<20),0)
   b=fixture();parse(b);b[100]^=1;self.assertEqual(parse(b,rehash=False),0)
   b=fixture();struct.pack_into('<Q',b,24+40,(1<<64)-512);self.assertEqual(parse(b),0)
if __name__=='__main__':unittest.main()
