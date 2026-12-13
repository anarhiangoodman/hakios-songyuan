"""Execute the production IOSurface page exporter against fragmented descriptors."""
import pathlib,subprocess,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class Pages(unittest.TestCase):
 def test_fragmentation_and_refusals(self):
  source=(ROOT/'hackios-xnu-kernel/xnu/files/iokit/Kernel/MiniIOSurface.cpp').read_text()
  fn=source[source.index('IOReturn\nMiniIOSurfaceScanoutPages('):]
  code='''#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <assert.h>
#include "MiniScanoutPages.h"
using IOReturn=int;using IOByteCount=uint64_t;
enum{kIOReturnBadArgument=1,kIOReturnNotReady=2,kIOReturnUnsupported=3,kIOReturnVMError=4,kIOReturnSuccess=0,kIOMemoryMapperNone=0};
#define PAGE_SIZE 16384
struct IOMemoryDescriptor{uint64_t bytes=32768;unsigned calls=0;bool bad=false;uint64_t getLength(){return bytes;}uint64_t getPhysicalSegment(uint64_t off,IOByteCount *run,int){calls++;*run=4096;return bad&&calls==2?3:0xa00000000ULL+off*2;}};
struct MiniIOSurface{IOMemoryDescriptor *backing,*client,*memory;uint64_t backingOffset;uint64_t backingLength;struct{uint64_t allocSize,offset;}info;};
'''+fn+'''
int main(){IOMemoryDescriptor m;MiniIOSurface s={nullptr,nullptr,&m,0,0,{8192,0}};uint64_t p[4]={};uint32_t n=99;
 assert(MiniIOSurfaceScanoutPages(&s,p,4,&n)==0 && n==2 && p[1]-p[0]==8192);
 m.calls=0;m.bad=true;assert(MiniIOSurfaceScanoutPages(&s,p,4,&n)==4 && n==0 && p[0]==0);
 m.bad=false;s.info.offset=1;assert(MiniIOSurfaceScanoutPages(&s,p,4,&n)==3 && n==0);
 s.info.offset=0;assert(MiniIOSurfaceScanoutPages(&s,p,1,&n)==1 && n==0);
 s.backing=&m;s.backingLength=8192;s.backingOffset=24576;assert(MiniIOSurfaceScanoutPages(&s,p,4,&n)==0 && n==2);
 s.backingLength=4096;assert(MiniIOSurfaceScanoutPages(&s,p,4,&n)==1 && n==0);
 s.backingLength=8192;s.backingOffset=28672;assert(MiniIOSurfaceScanoutPages(&s,p,4,&n)==1 && n==0);
 assert(!miniScanoutPageRange(UINT64_MAX-4095,8192,UINT64_MAX,4,&n));
 assert(!miniScanoutPhysicalPage(1ULL<<40,4096));assert(!miniScanoutPhysicalPage(4096,4095));
 assert(MiniIOSurfaceScanoutPages(nullptr,p,4,&n)==1 && n==0);
 return 0;}
'''
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++14','-fsanitize=address,undefined','-I',str(ROOT/'hackios-xnu-kernel/xnu/files/iokit/Kernel'),str(p/'test.cpp'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
