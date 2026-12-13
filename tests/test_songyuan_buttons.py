import pathlib,subprocess,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class Buttons(unittest.TestCase):
 def test_debounce_held_at_boot_and_distinct_keys(self):
  source=(ROOT/'hackios-xnu-kernel/xnu/files/bsd/dev/songyuan/songyuan_buttons.inc').read_text()
  a=source.index('struct syb_key');b=source.index('\nstatic int\nsyb_read',a)
  body='''#include <stdbool.h>
#include <assert.h>
#define ANNIBALE_BUTTON_DOWN 4
#define ANNIBALE_BUTTON_UP 5
#define annibale_tl(...) ((void)0)
static int count,types[8],codes[8];
static void annibale_touch_post(int t,unsigned c,int x,int y){types[count]=t;codes[count++]=c;}
'''+source[a:b]+'''
int main(void){struct syb_key p={.mask=128,.code=1},v={.mask=64,.code=3},u={.mask=1,.code=2,.samples=3,.active_low=true};
 syb_update(&p,128);syb_update(&p,128);assert(!count && !p.live);
 syb_update(&p,0);syb_update(&p,0);assert(!count && p.live);
 syb_update(&p,128);syb_update(&p,0);syb_update(&p,0);assert(!count);
 syb_update(&p,128);syb_update(&p,128);syb_update(&p,128);assert(count==1 && types[0]==4 && codes[0]==1);
 syb_update(&v,0);syb_update(&v,0);syb_update(&v,64);syb_update(&v,64);assert(count==2 && codes[1]==3);
 syb_update(&p,0);syb_update(&p,0);assert(count==3 && types[2]==5 && codes[2]==1);
 syb_update(&u,0);syb_update(&u,0);syb_update(&u,0);assert(count==3 && !u.live);
 syb_update(&u,1);syb_update(&u,1);syb_update(&u,1);assert(count==3 && u.live);
 syb_update(&u,0);syb_update(&u,0);assert(count==3);
 syb_update(&u,0);assert(count==4 && types[3]==4 && codes[3]==2);
 syb_update(&u,1);syb_update(&u,1);syb_update(&u,1);
 assert(count==5 && types[4]==5 && codes[4]==2);return 0;}
'''
  with tempfile.TemporaryDirectory() as td:
   p=pathlib.Path(td);(p/'t.c').write_text(body);subprocess.run(['clang','-fsanitize=address,undefined',p/'t.c','-o',p/'t'],check=True);subprocess.run([p/'t'],check=True)
 def test_observer_only_and_error_completion(self):
  source=(ROOT/'hackios-xnu-kernel/xnu/files/bsd/dev/songyuan/songyuan_buttons.inc').read_text()
  a=source.index('static int\nsyb_read');b=source.index('static void\nsyb_thread',a)
  body=r"""#include <stdint.h>
#include <errno.h>
#include <assert.h>
typedef uintptr_t vm_offset_t;
#define NSEC_PER_USEC 1
static vm_offset_t syb_observer=0x100000;
static unsigned syb_apid=17,mode,writes,locks;
static uint64_t now;
void annibale_spmi_lock(void){assert(!locks);locks++;}
void annibale_spmi_unlock(void){assert(locks==1);locks--;}
static uint64_t mach_absolute_time(void){return now+=100;}
static void clock_interval_to_deadline(unsigned n,unsigned scale,uint64_t*p){*p=now+n*scale;}
static void wr(uintptr_t a,uint32_t v){assert(a==syb_observer+0x20*17 && v==((1u<<27)|(0x10<<4)));writes++;}
static uint32_t rd(uintptr_t a){if(a==syb_observer+0x20*17+0x18)return 0x80;
 assert(a==syb_observer+0x20*17+8);return mode==0?1:mode==1?0:mode==2?3:mode==3?5:9;}
"""+source[a:b].replace('__asm__ volatile ("dsb sy" ::: "memory");','/* host MMIO model */')+r"""
int main(void){for(mode=0;mode<5;mode++){uint8_t v=0x55;now=0;int e=syb_read(0x10,&v);
 assert(!locks && writes==mode+1);if(!mode)assert(!e && v==0x80);
 else assert(e==(mode==1?ETIMEDOUT:EIO) && v==0x55);assert(now<2500);}return 0;}
"""
  with tempfile.TemporaryDirectory() as td:
   p=pathlib.Path(td);(p/'t.c').write_text(body);subprocess.run(['clang','-fsanitize=address,undefined',p/'t.c','-o',p/'t'],check=True);subprocess.run([p/'t'],check=True)
if __name__=='__main__':unittest.main()
