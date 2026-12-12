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
#define APFS_WMAP_MAX 2
#define APFS_WDRAIN_MS 2000
#define NSEC_PER_MSEC 1
#define LCK_SLEEP_DEFAULT 0
#define THREAD_UNINT 0
#define THREAD_TIMED_OUT 1
typedef char *caddr_t;
typedef void *event_t;
struct apfs_wmount { int wm_spin;unsigned wm_nmap,wm_slow_drains;bool wm_data_dirty;struct {uint64_t addr,end,left,id,off;} wm_map[2];};
struct apfs_mount {struct apfs_wmount *am_w;};
static void clock_interval_to_deadline(int a,int b,uint64_t*c){*c=a*b;}
static void lck_spin_lock(int*p){(void)p;}
static void lck_spin_unlock(int*p){(void)p;}
static int lck_spin_sleep_deadline(int*p,int a,caddr_t b,int c,uint64_t d){return THREAD_TIMED_OUT;}
'''
   main='''int main(void){struct apfs_wmount w={0};struct apfs_mount m={&w};assert(!apfs_wmap_reserve(&m));assert(!apfs_wmap_add(&m,30,1,9,0));assert(!apfs_wmap_reserve(&m));assert(!apfs_wmap_add(&m,40,2,10,4096));unsigned char saved[sizeof(w.wm_map)];memcpy(saved,w.wm_map,sizeof(saved));assert(apfs_wmap_reserve(&m)==EBUSY);assert(w.wm_nmap==2);assert(!memcmp(saved,w.wm_map,sizeof(saved)));assert(apfs_wmap_add(&m,99,1,20,0)==EBUSY);assert(!memcmp(saved,w.wm_map,sizeof(saved)));return 0;}'''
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
