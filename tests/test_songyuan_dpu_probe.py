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
#include <stdarg.h>
using vm_offset_t=uintptr_t;
#define TUNABLE(t,n,k,v) t n=v
static char log_lines[4096];
static size_t log_used;
static void IOLog(const char *format, ...) {
    va_list ap;
    va_start(ap, format);
    int n = vsnprintf(log_lines + log_used, sizeof(log_lines) - log_used, format, ap);
    va_end(ap);
    assert(n >= 0 && (size_t)n < sizeof(log_lines) - log_used);
    log_used += (size_t)n;
}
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
 mdss[(0x2c000+0x1000+0x5c)/4]=0x12340000 | 4800;
 mdss[(0x2c000+0x1000+0x00)/4]=0xab;
 mdss[(0x2c000+0x1000+0x04)/4]=0xcd;
 mdss[(0x2c000+0x34)/4]=0xbad;
 mdss[(0x2c000+0x1000+0x14)/4]=0xa300258;
 mdss[(0x2c000+0x1000+0x18)/4]=0x258;
 mdss[(0x2c000+0x1000+0x1c)/4]=0xa300258;
 mdss[(0x2c000+0x1000+0x20)/4]=0x258;
 smmu[0x20/4]=4;smmu[0x24/4]=0;
 smmu[0x800/4]=0x80000800;smmu[0xc00/4]=2;
 memcpy(before,mdss,sizeof(mdss));memcpy(sbefore,smmu,sizeof(smmu));
 songyuanDpuProbe(0xfc800000,4800,2608);
 assert(maps==2 && syDpuCtlMask==1 && syDpuPipeMask==1 && syDpuSampleUS==100000);
 assert(!memcmp(before,mdss,sizeof(mdss)) && !memcmp(sbefore,smmu,sizeof(smmu)));
 assert(strstr(log_lines,"pitch=12c0 format=ab unpack=cd"));
 assert(strstr(log_lines,"src=a300258 xy=258 dst=a300258 xy=258"));
 assert(!strstr(log_lines,"format=bad"));
 songyuanDpuProbe(0xfc800000,4800,2608);assert(maps==2);
 assert(syDpuRead(0xffffffff)==0 && syDisplayRead(3)==0);
 syDpuProbed=false;mdss[0]=0xb0000000;maps=0;
 songyuanDpuProbe(0xfc800000,4800,2608);assert(maps==1);
 syDpuProbed=false;gSongyuanDPUProbe=0;mdss[0]=0xd0000000;maps=0;
 songyuanDpuProbe(0xfc800000,4800,2608,true);assert(maps==2);
 return 0;}
'''
  with tempfile.TemporaryDirectory() as d:
   q=pathlib.Path(d);(q/'test.cpp').write_text(harness)
   subprocess.run(['clang++','-std=c++14','-fsanitize=address,undefined',str(q/'test.cpp'),'-o',str(q/'test')],check=True)
   subprocess.run([str(q/'test')],check=True)

 def test_scanout_geometry_bounds(self):
  header=ROOT/'hackios-xnu-kernel/xnu/files/iokit/Kernel/MiniSongyuanScanoutGeometry.h'
  harness='''#include <assert.h>
#include "MiniSongyuanScanoutGeometry.h"
int main(){
 SongyuanScanoutRect r[2]; uint32_t py=0;
 assert(songyuanScanoutGeometry(1125,2436,4512,1200,2608,r,py));
 assert(r[0].x==0 && r[0].width==562 && r[1].x==562 && r[1].width==563);
 assert(r[0].phaseX==(uint32_t)((562ULL<<21)/600) && r[1].phaseX==(uint32_t)((563ULL<<21)/600));
 assert(py==(uint32_t)((2436ULL<<21)/2608));
 assert(songyuanScanoutGeometry(1200,2608,4800,1200,2608,r,py));
 assert(r[0].width==600 && r[1].width==600 && r[0].phaseX==(1u<<21) && py==(1u<<21));
 assert(!songyuanScanoutGeometry(1125,2436,4500,1200,2608,r,py));
 assert(!songyuanScanoutGeometry(1125,2436,4496,1200,2608,r,py));
 assert(!songyuanScanoutGeometry(1125,2436,0x10000,1200,2608,r,py));
 assert(!songyuanScanoutGeometry(1125,2436,4512,1201,2608,r,py));
 assert(!songyuanScanoutGeometry(1,2436,16,1200,2608,r,py));
 assert(!songyuanScanoutGeometry(4097,2436,16400,1200,2608,r,py));
 return 0;}
'''
  with tempfile.TemporaryDirectory() as d:
   q=pathlib.Path(d);(q/'test.cpp').write_text(harness)
   subprocess.run(['clang++','-std=c++14','-fsanitize=address,undefined','-I',str(header.parent),str(q/'test.cpp'),'-o',str(q/'test')],check=True)
   subprocess.run([str(q/'test')],check=True)
