import pathlib,subprocess,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class Teardown(unittest.TestCase):
 def test_faults_retain_ownership(self):
  patch=(ROOT/'patches/kernel/0007-songyuan-smmu-ownership.patch').read_text()
  hunk=patch.split('@@',2)[2].split('@@',1)[0].splitlines()[1:]
  source='\n'.join(line[1:] for line in hunk if line.startswith((' ','+')))
  a=source.index('static bool\nsmmu_ctx_down');b=source.index('\nstatic bool',a+1)
  harness=r'''
#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
struct gen8_smmu_ctx { bool active; unsigned slot,cb; };
static unsigned gen8_smmu_va=1,regs[8],mode;
#define SMMU_S2CR(x) 0
#define SMMU_SMR(x) 1
#define SMMU_S2CR_FAULT 0x20000u
static void g8_wr(unsigned b,unsigned o,unsigned v) { if(mode!=2) regs[o]=v; }
static unsigned g8_rd(unsigned b,unsigned o) { return regs[o]; }
static bool smmu_tlb_sync(struct gen8_smmu_ctx*c,bool all) { return mode!=1; }
'''
  main=r'''
int main(void) {
 struct gen8_smmu_ctx c={true,0,2};
 mode=1; assert(!smmu_ctx_down(&c)); assert(c.active);
 mode=0; assert(smmu_ctx_down(&c)); assert(!c.active);
 c.active=true; mode=2; regs[2]=1; assert(!smmu_ctx_down(&c)); assert(c.active);
 gen8_smmu_va=0; assert(!smmu_ctx_down(&c)); assert(c.active);
 c.active=false; assert(smmu_ctx_down(&c)); return 0;
}
'''
  with tempfile.TemporaryDirectory() as d:
   d=pathlib.Path(d);p=d/'test.c';p.write_text(harness+source[a:b]+main)
   subprocess.run(['clang','-fsanitize=address,undefined',str(p),'-o',str(d/'test')],check=True,capture_output=True)
   subprocess.run([str(d/'test')],check=True,capture_output=True)
if __name__=='__main__':unittest.main()
