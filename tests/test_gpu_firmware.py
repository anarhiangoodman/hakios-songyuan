import importlib.util,pathlib,struct,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('fw',ROOT/'tools/check-gpu-firmware.py');fw=importlib.util.module_from_spec(spec);spec.loader.exec_module(fw)
class Firmware(unittest.TestCase):
    def block(self,addr,data,kind=0xefbeadde):return struct.pack('<4I',addr,len(data),kind,0)+data
    def test_valid_and_metadata(self):
        self.assertEqual(len(fw.blocks(self.block(0,b'x',2)+self.block(0x10007ffc,b'abcd'))),2)
    def test_invalid(self):
        for data in [b'x',self.block(0x10007ffc,b'abcdefgh'),self.block(0x3ffc,b'abcdefgh'),self.block(0,b'x'),self.block(0x20000000,b'abcd'),struct.pack('<4I',0,50,0,0)]:
            with self.subTest(data=data):
                with self.assertRaises(ValueError):fw.blocks(data)
if __name__=='__main__':unittest.main()
