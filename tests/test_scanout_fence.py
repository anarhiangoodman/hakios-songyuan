"""A display offer must not accept future, zero, or ambiguous GPU fences."""
import pathlib,subprocess,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class ScanoutFence(unittest.TestCase):
 def test_sequence_ring(self):
  header=ROOT/'hackios-xnu-kernel/xnu/files/iokit/Kernel/MiniScanoutFence.h'
  code='''#include <assert.h>
#include <stdbool.h>
#include "MiniScanoutFence.h"
int main(void){
 assert(!miniScanoutFenceIssued(0,0));assert(!miniScanoutFenceIssued(0,10));
 assert(miniScanoutFenceIssued(10,10));assert(miniScanoutFenceIssued(9,10));
 assert(!miniScanoutFenceIssued(11,10));
 assert(miniScanoutFenceIssued(0xfffffffeu,1));
 assert(!miniScanoutFenceIssued(2,0xfffffffeu));
 assert(!miniScanoutFenceIssued(0x80000001u,1));
 for(unsigned n=1;n<10000;n++){assert(miniScanoutFenceIssued(n,n));assert(!miniScanoutFenceIssued(n+1,n));}
 return 0;}
'''
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.c').write_text(code)
   subprocess.run(['clang','-Wall','-Wextra','-Werror','-I',str(header.parent),str(p/'test.c'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)

 def test_scanout_wait_failure_and_surface_reuse(self):
  source=(ROOT/'hackios-xnu-kernel/xnu/files/iokit/Kernel/AnnibaleGPU.cpp').read_text()
  a=source.index('IOReturn\nMiniIOSurfacePrepareScanout(');b=source.index('/* The processor governor',a)
  code='''#include <stdint.h>
#include <stddef.h>
#include <assert.h>
#include "MiniScanoutFence.h"
using IOReturn=int;
enum {kIOReturnSuccess=0,kIOReturnBadArgument=1,kIOReturnNotReady=2,kIOReturnTimeout=3,kIOReturnBusy=4};
struct MiniIOSurface{uint32_t drawn;};
static int lock,held;static int *gGPULock=&lock;static bool gGPUReported,ready=true,done=true,change;
static MiniIOSurface surface={5};
static void IOLockLock(int*){assert(!held);held=1;}
static void IOLockUnlock(int*){assert(held);held=0;}
static bool annibale_gpu_ready(){return ready;}
static uint32_t annibale_gpu_last(){return 5;}
static bool gpuWait(uint32_t f,uint64_t ms){assert(held && f==5 && ms<=100);if(change)surface.drawn=6;return done;}
'''+source[a:b]+'''
int main(){uint32_t out=99;
 assert(MiniIOSurfacePrepareScanout(&surface,20,&out)==0 && out==5 && !held);
 surface.drawn=6;assert(MiniIOSurfacePrepareScanout(&surface,20,&out)==1 && out==0 && !held);
 surface.drawn=5;done=false;assert(MiniIOSurfacePrepareScanout(&surface,20,&out)==3 && out==0 && !held);
 done=true;change=true;assert(MiniIOSurfacePrepareScanout(&surface,20,&out)==4 && out==0 && !held);
 change=false;surface.drawn=5;ready=false;assert(MiniIOSurfacePrepareScanout(&surface,20,&out)==2 && out==0 && !held);
 assert(MiniIOSurfacePrepareScanout(nullptr,20,&out)==1 && out==0);
 assert(MiniIOSurfacePrepareScanout(&surface,101,&out)==1);
 assert(MiniIOSurfacePrepareScanout(&surface,20,nullptr)==1);
 return 0;}
'''
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++14','-Wall','-Wextra','-Werror','-I',str(ROOT/'hackios-xnu-kernel/xnu/files/iokit/Kernel'),str(p/'test.cpp'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
