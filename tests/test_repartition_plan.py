"""Exercise the actual offline GPT replacement planner with synthetic layouts."""
import importlib.util,subprocess,tempfile,unittest,struct,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=ROOT/'hackios-xnu-kernel/tools/tests/test-userdata-dual-carve.py';sp=importlib.util.spec_from_file_location('fixture',p);f=importlib.util.module_from_spec(sp);sp.loader.exec_module(f)
SCRIPT=ROOT/'hackios-xnu-kernel/tools/songyuan/repartition-plan.py'
class Layout(unittest.TestCase):
 def run_plan(self,bad=False):
  with tempfile.TemporaryDirectory() as t:
   d=Path(t);end=f.LAST_USABLE//512*512-1;start=end+1-(32<<30)//4096;first=4321792
   parts=[(0,'boot',f.FIRST_USABLE,1000),(33,'userdata',first,start-1),(34,'unixnu',start,end)]
   if bad:parts.append((35,'extra',end+1,f.LAST_USABLE))
   h,b=f.gpt(parts,backup_attrs={0:1<<50});(d/'gpt-head.bin').write_bytes(h);(d/'gpt-tail.bin').write_bytes(b)
   sb=bytearray(4096);struct.pack_into('<I',sb,1024,0xf2f52010);struct.pack_into('<II',sb,1040,12,9);struct.pack_into('<Q',sb,1060,start-first);struct.pack_into('<I',sb,1092,(start-first)//512-10);(d/'userdata-meta-before.bin').write_bytes(sb)
   r=subprocess.run([sys.executable,SCRIPT,d],capture_output=True,text=True)
   if bad:self.assertNotEqual(r.returncode,0);self.assertFalse((d/'gpt-head.new').exists());return
   self.assertEqual(r.returncode,0,r.stderr)
   import json
   m=json.loads((d/'repartition-plan.json').read_text());self.assertEqual([p['bytes'] for p in m['partitions']],[16<<30,32<<30,32<<20]);self.assertEqual(m['userdata']['f2fs_target_blocks']%512,0);self.assertGreaterEqual(m['userdata']['f2fs_before_blocks']-m['userdata']['f2fs_target_blocks'],(16<<30|32<<20)//4096)
   nh=(d/'gpt-head.new').read_bytes();nb=(d/'gpt-tail.new').read_bytes();ok,ph,bh,e=f.carve.check('test',nh,nb,f.DISK,same=False);self.assertTrue(ok)
   _,pe,_=f.carve.entries_of(nh,ph,0);_,be,_=f.carve.entries_of(nb,bh,f.DISK-8);self.assertEqual(be[0]['attrs'],1<<50);self.assertEqual(pe[0]['attrs'],0);self.assertNotIn('unixnu',[x['name'] for x in e]);self.assertEqual(e[34]['last']+1,e[35]['first']);self.assertEqual(e[35]['last']+1,e[36]['first'])
 def test_replace_preserves_unrelated_attributes(self):self.run_plan()
 def test_reject_nonterminal_unixnu(self):self.run_plan(True)
if __name__=='__main__':unittest.main()
