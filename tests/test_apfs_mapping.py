"""Exercise production blockmap bounds and full-table refusal in a host harness."""
import subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class Mapping(unittest.TestCase):
 def test_production_mapping_contract(self):
  with tempfile.TemporaryDirectory() as temp:
   d=Path(temp);subprocess.run(['python3',ROOT/'tools/prepare-runtime.py','--out',d/'port'],check=True,stdout=subprocess.DEVNULL)
   src=d/'port/hackios-xnu-kernel/xnu/files/bsd/miscfs/apfs'
   s=(src/'apfs_vfsops_write.inc').read_text();a=s.index('int\napfs_wmap_reserve');b=s.index('\nbool\napfs_wdata_dirty',a);functions=s[a:b]
   h='''#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
#include <errno.h>
#include <string.h>
#define APFS_WMAP_MAX 8
#define MIN(a,b) ((a)<(b)?(a):(b))
#define MAX(a,b) ((a)>(b)?(a):(b))
#define APFS_WDRAIN_MS 2000
#define NSEC_PER_MSEC 1
#define LCK_SLEEP_DEFAULT 0
#define THREAD_UNINT 0
#define THREAD_TIMED_OUT 1
typedef char *caddr_t;
typedef void *event_t;
struct apfs_wmount { int wm_spin;unsigned wm_bs,wm_nmap,wm_slow_drains;bool wm_data_dirty;struct {uint64_t addr,end,left,id,off;} wm_map[8];};
struct apfs_mount {struct apfs_wmount *am_w;};
static void clock_interval_to_deadline(int a,int b,uint64_t*c){*c=a*b;}
static void wakeup(caddr_t p){}
static void lck_spin_lock(int*p){(void)p;}
static void lck_spin_unlock(int*p){(void)p;}
static int lck_spin_sleep_deadline(int*p,int a,caddr_t b,int c,uint64_t d){return THREAD_TIMED_OUT;}
'''
   main=r"""int main(void){struct apfs_wmount w={.wm_bs=4096};struct apfs_mount m={&w};
 assert(!apfs_wmap_add(&m,30,4,9,0));assert(!apfs_wmap_add(&m,32,4,9,8192));
 assert(w.wm_nmap==1 && w.wm_map[0].addr==30 && w.wm_map[0].end==36);
 assert(!apfs_wmap_sent(&w,30,32));assert(w.wm_map[0].addr==32 && w.wm_map[0].left==4);
 assert(!apfs_wmap_sent(&w,30,32));assert(w.wm_map[0].addr==32 && w.wm_map[0].left==4);
 assert(!apfs_wmap_sent(&w,33,34));assert(w.wm_nmap==2);
 assert(!apfs_wmap_sent(&w,32,36));assert(!w.wm_nmap);
 for(unsigned i=0;i<8;i++)assert(!apfs_wmap_add(&m,30+10*i,4,i,0));
 unsigned char saved[sizeof(w.wm_map)];memcpy(saved,w.wm_map,sizeof(saved));
 assert(apfs_wmap_reserve(&m)==EBUSY && w.wm_nmap==8);
 assert(apfs_wmap_sent(&w,31,32)==EBUSY && !memcmp(saved,w.wm_map,sizeof(saved)));
 assert(apfs_wmap_add(&m,999,1,20,0)==EBUSY && !memcmp(saved,w.wm_map,sizeof(saved)));
 /* Reference model: union repeated mappings and subtract partial/repeated I/O. */
 unsigned seed=1;for(unsigned round=0;round<100;round++){
 memset(&w,0,sizeof(w));w.wm_bs=4096;unsigned char bits[64]={0};
 for(unsigned op=0;op<100;op++){
 seed=seed*1664525u+1013904223u;unsigned lo=seed%56;
 seed=seed*1664525u+1013904223u;unsigned hi=lo+1+seed%8;
 seed=seed*1664525u+1013904223u;
 int e;if(seed&1){e=apfs_wmap_add(&m,lo,hi-lo,9,lo*4096);if(!e)memset(bits+lo,1,hi-lo);}
 else {e=apfs_wmap_sent(&w,lo,hi);if(!e)memset(bits+lo,0,hi-lo);}
 unsigned char actual[64]={0};for(unsigned j=0;j<w.wm_nmap;j++){
 assert(w.wm_map[j].left==w.wm_map[j].end-w.wm_map[j].addr);
 for(unsigned k=w.wm_map[j].addr;k<w.wm_map[j].end;k++){assert(!actual[k]);actual[k]=1;}}
 assert(!memcmp(bits,actual,sizeof(bits)));
 }}return 0;}"""
   (d/'test.c').write_text(h+functions+main)
   subprocess.run(['clang','-fsanitize=address,undefined',d/'test.c','-o',d/'test'],check=True);subprocess.run([d/'test'],check=True)
   # Compile the actual bound expression, then simulate cluster's vector/page trimming.
   s=(src/'apfs_vnops_write.inc').read_text();a=s.index('uint64_t request = ')+len('uint64_t request = ');expr=s[a:s.index(';',a)]
   (d/'bounds.c').write_text('''#include <stdint.h>
#include <assert.h>
#define PAGE_SIZE_64 16384
#define MIN(a,b) ((a)<(b)?(a):(b))
struct args {uint64_t a_size;};
int main(void){for(uint64_t off=0;off<65536;off+=512)for(uint64_t size=512;size<=131072;size*=2){struct args arg={size},*ap=&arg;uint64_t request='''+expr+''';assert(request>0 && request<=size);assert((off%16384)+request<=16384);uint64_t remaining=16384-off%16384;assert(request<=remaining);}return 0;}''')
   subprocess.run(['clang','-fsanitize=undefined',d/'bounds.c','-o',d/'bounds'],check=True);subprocess.run([d/'bounds'],check=True)
if __name__=='__main__':unittest.main()
