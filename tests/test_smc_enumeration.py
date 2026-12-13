"""The empty SMC table must terminate the actual 23G90 caller contract."""
import pathlib, subprocess, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class SMC(unittest.TestCase):
 def test_empty_table_stops_enumeration_and_retains_missing_key_status(self):
  source=(ROOT/'hackios-xnu-kernel/xnu/files/iokit/Kernel/AnnibaleSMC.cpp').read_text()
  start=source.index('static uint8_t\nann_smc_empty_status')
  end=source.index('\n/* Live protocol counters',start)
  code='''#include <stdint.h>
#include <assert.h>
#define ANN_SMC_INDEX_END 0xb8
#define ANN_SMC_KEY_NOTFOUND 0x84
'''+source[start:end]+'''
/* libSMC 23G90 SMCGetKeyFromIndex: 0xb8 -> -4, any other nonzero -> -3. */
static int caller_status(uint8_t status){return !status ? 0 : status==0xb8 ? -4 : -3;}
int main(void){
 unsigned requests=0;
 for(unsigned index=0;index<100;index++){
  requests++;
  if(caller_status(ann_smc_empty_status(8))==-4)break;
 }
 assert(requests==1);
 for(unsigned op=0;op<256;op++)
  assert(ann_smc_empty_status(op)==(op==8?0xb8:0x84));
 return 0;
}
'''
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.c').write_text(code)
   subprocess.run(['clang','-Wall','-Wextra','-Werror',str(p/'test.c'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
