#!/usr/bin/env python3
import hashlib, importlib.util, json, os, pathlib, struct, sys, tempfile, unittest, zlib
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
def module(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'tools'/(name+'.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
INSPECT=module('inspect-root');PACK=module('pack-loader');CYCLE=module('cycle-loader')
class Root(unittest.TestCase):
    def fixture(self):
        b=bytearray(4096);struct.pack_into('<8sIIQ',b,0,b'SHNGROOT',2,4,8<<20)
        for i,(n,off,size,bs,flags) in enumerate([('OS',1<<20,1<<20,512,1),('SystemOS',2<<20,1<<20,512,1),('OS.vroot',3<<20,17,4096,3),('SystemOS.vroot',4<<20,17,4096,3)]):struct.pack_into('<32sQQII',b,24+128*i,n.encode(),off,size,bs,flags)
        return self.seal(b)
    def seal(self,b):b[4064:]=hashlib.sha256(b[:4064]).digest();return b
    def test_valid(self):self.assertEqual(len(INSPECT.parse(self.fixture(),32<<30)['entries']),4)
    def test_corruption(self):
        b=self.fixture();b[26]^=1
        with self.assertRaises(ValueError):INSPECT.parse(b,32<<30)
    def test_bad_entries(self):
        for off,fmt,v in [(8,'I',1),(12,'I',9),(16,'Q',33<<30),(24+32,'Q',512),(24+40,'Q',2**64-1),(24+128+32,'Q',1<<20),(24+52,'I',3)]:
            with self.subTest(offset=off):
                b=self.fixture();struct.pack_into('<'+fmt,b,off,v)
                with self.assertRaises(ValueError):INSPECT.parse(self.seal(b),32<<30)
    def test_root_contract(self):
        b=self.fixture();b[24:56]=b'wrong'+bytes(27)
        with self.assertRaises(ValueError):INSPECT.parse(self.seal(b),32<<30)
class Image(unittest.TestCase):
    def fixture(self,path):
        raw=bytearray(176+0x300000+32);raw[56:60]=b'ARMd';struct.pack_into('<Q',raw,8,0xc6900000);struct.pack_into('<Q',raw,16,len(raw));raw[176+0x300000:176+0x300000+4]=b'XNUP'
        dtb=struct.pack('>II',0xd00dfeed,8);import gzip
        kernel=gzip.compress(raw)+dtb;h=bytearray(4096);h[:8]=b'ANDROID!';struct.pack_into('<I',h,8,len(kernel));struct.pack_into('<I',h,40,4)
        path.write_bytes(h+kernel+bytes(-len(kernel)%4096));return raw
    def test_roundtrip_and_signature(self):
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d);source=d/'base.img';raw=self.fixture(source);efi=d/'loader.efi';efi.write_bytes(b'MZ'+bytes(100));out=d/'result.img';r=PACK.pack(source,efi,out)
            b=out.read_bytes();ks=struct.unpack_from('<I',b,8)[0];new=zlib.decompressobj(31).decompress(b[4096:4096+ks]);self.assertEqual(raw[176:176+0x300000],new[176:176+0x300000]);self.assertEqual(r['loader_sha256'],hashlib.sha256(efi.read_bytes()).hexdigest())
            b=bytearray(source.read_bytes());struct.pack_into('<I',b,1580,4);b+=b'BAD!';source.write_bytes(b)
            with self.assertRaises(ValueError):PACK.pack(source,efi,out)
class Waiting(unittest.TestCase):
    def test_usb_transition_is_retryable(self):
        from unittest.mock import patch
        calls=[RuntimeError('offline'),False,True]
        def probe():
            item=calls.pop(0)
            if isinstance(item,Exception):raise item
            return item
        with patch.object(CYCLE.time,'sleep'):CYCLE.wait_for(probe,1,'transition failed')
        self.assertEqual(calls,[])
    def test_deadline(self):
        with self.assertRaises(TimeoutError):CYCLE.wait_for(lambda:False,0,'offline')
class PayloadOptions(unittest.TestCase):
    def test_cpufreq_dcs_battery_cmdline(self):
        from unittest.mock import patch
        bp=module('build-runtime-payload')
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d);k=d/'mach';k.write_bytes(b'k');out=d/'p.bin'
            def fake_run(argv,check=True):out.write_bytes(b'XNUP')
            with patch.object(bp.subprocess,'run',side_effect=fake_run):
                r=bp.package(ROOT/'hackios-xnu-kernel',k,out,None,60,1,cpufreq=1,fb_dcs=4,battery=True,tu_debug='gmem,nocb',tu_cb_off=True,adsp=True,speaker=True,pcie=3,metal_flow=4)
            self.assertIn('cpufreq=1',r['cmdline'])
            self.assertIn('fb_dcs=4',r['cmdline'])
            self.assertIn('battery=1',r['cmdline'])
            self.assertIn('tu-debug=gmem,nocb',r['cmdline'])
            self.assertIn('tu-cb=0',r['cmdline'])
            self.assertIn('annibale_adsp=1',r['cmdline'])
            self.assertIn('annibale_speaker=1',r['cmdline'])
            self.assertIn('pcie=3',r['cmdline'])
            self.assertIn('metal-flow=4',r['cmdline'])
            self.assertIn('autounlock=0',r['cmdline'])
            self.assertEqual((r['cpufreq'],r['fb_dcs'],r['battery_enabled'],r['tu_debug'],r['tu_cb_off'],r['adsp_enabled'],r['speaker_enabled'],r['pcie'],r['metal_flow']),(1,4,True,'gmem,nocb',True,True,True,3,4))
            with self.assertRaises(ValueError):bp.package(ROOT/'hackios-xnu-kernel',k,out,None,60,1,cpufreq=9)
            with self.assertRaises(ValueError):bp.package(ROOT/'hackios-xnu-kernel',k,out,None,60,1,fb_dcs=9)
            with self.assertRaises(ValueError):bp.package(ROOT/'hackios-xnu-kernel',k,out,None,60,1,tu_debug='bad flag')
            with self.assertRaises(ValueError):bp.package(ROOT/'hackios-xnu-kernel',k,out,None,60,1,pcie=99)
            with self.assertRaises(ValueError):bp.package(ROOT/'hackios-xnu-kernel',k,out,None,60,1,metal_flow=9)
if __name__=='__main__':unittest.main()
