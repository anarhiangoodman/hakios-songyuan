"""Fault injection against the actual CX probe rollback and return gate."""
import pathlib, subprocess, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class Power(unittest.TestCase):
    def test_rollback(self):
        # Extract from the distributable patch, not an ignored build tree.
        patch=(ROOT/'patches/kernel/0004-songyuan-cx-power-probe.patch').read_text()
        part=patch.split('+++ b/xnu/files/bsd/dev/songyuan/songyuan_gpu_power.inc\n',1)[1]
        part=part.split('\ndiff --git ',1)[0]
        source='\n'.join(line[1:] for line in part.splitlines() if line.startswith('+'))
        source=source.replace('__asm__ volatile ("dsb sy" ::: "memory");','')
        harness=r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#define GPUCC_CX_GDSCR 0
#define GPUCC_CX_GDS_HW 1
#define GPUCC_AHB 2
#define GPUCC_SMMU_VOTE 3
#define GDSCR_PWR_ON (1u<<31)
#define GDSCR_SW_COLLAPSE 1u
#define CBCR_CLK_ENABLE 1u
#define annibale_tl(...) ((void)0)
static unsigned gen8_gpucc, regs[4], writes, mode;
static uint32_t g8_rd(unsigned b,unsigned off) { return regs[off]; }
static void g8_wr(unsigned b,unsigned off,uint32_t value) {
 assert(!songyuan_gpu_return_safe());
 writes++; regs[off]=value;
}
static uint32_t g8_poll(unsigned b,unsigned off,uint32_t mask,uint32_t want,unsigned us,bool *ok) {
 *ok=!(mode==1 && want) && !(mode==2 && !want);
 regs[off]=*ok?want:(!want?mask:0); return regs[off];
}
'''
        harness=harness.replace('static void g8_wr','bool songyuan_gpu_return_safe(void);\nstatic void g8_wr')
        main=r'''
int main(void) {
 regs[0]=1; assert(songyuan_gpu_power_probe()); assert(writes==2); assert(songyuan_gpu_return_safe());
 writes=0; regs[0]=1; regs[1]=0; mode=1;
 assert(!songyuan_gpu_power_probe()); assert(writes==2); assert(songyuan_gpu_return_safe());
 writes=0; regs[0]=1; regs[1]=0; regs[2]=1; mode=0;
 assert(!songyuan_gpu_power_probe()); assert(writes==0); assert(songyuan_gpu_return_safe());
 regs[2]=0; regs[0]=1; regs[1]=0; mode=2;
 assert(!songyuan_gpu_power_probe()); assert(!songyuan_gpu_return_safe());
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d);c=d/'probe.c';c.write_text(harness+source+main)
            subprocess.run(['clang','-fsanitize=address,undefined',str(c),'-o',str(d/'probe')],check=True,capture_output=True)
            subprocess.run([str(d/'probe')],check=True,capture_output=True)
if __name__=='__main__':unittest.main()
