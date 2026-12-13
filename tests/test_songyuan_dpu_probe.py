"""Exercise actual v13 probe against a fake MMIO snapshot; forbid all writes."""
import pathlib,subprocess,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class DPUProbe(unittest.TestCase):
 def test_mmio_snapshot_is_unchanged(self):
  p=ROOT/'hackios-xnu-kernel/xnu/files/iokit/Kernel/MiniFramebufferSongyuanDPU.inc'
  source=p.read_text().split('static int songyuanDpuReport')[0]
  harness='''#include <stdint.h>
#include <assert.h>
#include <string.h>
#include <stdio.h>
using vm_offset_t=uintptr_t;
#define TUNABLE(t,n,k,v) t n=v
#define IOLog(...) ((void)0)
static uint32_t mdss[0x1c8800/4],smmu[0x100000/4],before[0x1c8800/4],sbefore[0x100000/4];
static unsigned maps;static uint64_t clock_us;
static uintptr_t ml_io_map(uint64_t pa,unsigned size){maps++;if(pa==0x09800000 && size==sizeof(mdss))return (uintptr_t)mdss;if(pa==0x15000000 && size==sizeof(smmu))return (uintptr_t)smmu;assert(0);return 0;}
static uint64_t mach_absolute_time(){return clock_us;}
static uint64_t micros(uint64_t t){return t;}
static void IOSleep(unsigned ms){clock_us+=ms*1000;}
'''+source+'''
int main(){
 songyuanDpuProbe(0xfc800000,4800,2608);assert(maps==0);
 gSongyuanDPUProbe=1;mdss[0]=0xd0000000;
 mdss[(0x20000+0xf4)/4]=2;mdss[(0x20000+0xfc)/4]=1u<<16;
 mdss[(0x2c000+0x1000+0x4c)/4]=0xfc800000;
 mdss[(0x2c000+0x1000+0x5c)/4]=4800;
 smmu[0x20/4]=4;smmu[0x24/4]=0;
 smmu[0x800/4]=0x80000800;smmu[0xc00/4]=2;
 memcpy(before,mdss,sizeof(mdss));memcpy(sbefore,smmu,sizeof(smmu));
 songyuanDpuProbe(0xfc800000,4800,2608);
 assert(maps==2 && syDpuCtlMask==1 && syDpuPipeMask==1 && syDpuSampleUS==100000);
 assert(!memcmp(before,mdss,sizeof(mdss)) && !memcmp(sbefore,smmu,sizeof(smmu)));
 songyuanDpuProbe(0xfc800000,4800,2608);assert(maps==2);
 assert(syDpuRead(0xffffffff)==0 && syDisplayRead(3)==0);
 syDpuProbed=false;mdss[0]=0xb0000000;maps=0;
 songyuanDpuProbe(0xfc800000,4800,2608);assert(maps==1);
 return 0;}
'''
  with tempfile.TemporaryDirectory() as d:
   q=pathlib.Path(d);(q/'test.cpp').write_text(harness)
   subprocess.run(['clang++','-std=c++14','-fsanitize=address,undefined',str(q/'test.cpp'),'-o',str(q/'test')],check=True)
   subprocess.run([str(q/'test')],check=True)
