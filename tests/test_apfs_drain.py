"""Run the production drain/completion code with a deterministic I/O scheduler."""
import subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'hackios-xnu-kernel/xnu/files/bsd/miscfs/apfs/apfs_vfsops_write.inc'
class Drain(unittest.TestCase):
 def run_c(self,body):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);(p/'t.c').write_text('#include <stdint.h>\n#include <stdbool.h>\n#include <assert.h>\n#include <stdlib.h>\n#include <string.h>\n#include <errno.h>\n'+body)
   subprocess.run(['clang','-fsanitize=address,undefined',p/'t.c','-o',p/'t'],check=True)
   subprocess.run([p/'t'],check=True)
 def test_liveness_error_and_no_lost_wakeup(self):
  s=SOURCE.read_text();a=s.index('static uint64_t\napfs_wio_drain');b=s.index('\n/* ------------------------------------------------------------------ commits */',a)
  self.run_c('''
#define APFS_WDRAIN_MS 2000
#define APFS_WDRAIN_TOTAL_MS 30000
#define NSEC_PER_MSEC 1
#define LCK_SLEEP_DEFAULT 0
#define THREAD_UNINT 0
#define MIN(a,b) ((a)<(b)?(a):(b))
#define printf(...) ((void)0)
typedef void *event_t;
struct apfs_wmount {unsigned wm_nmap,wm_io,wm_waiting,wm_slow_drains;uint64_t wm_io_completed;int wm_io_error,wm_spin;struct {uint64_t id,off,left,end,addr;}wm_map[4];};
struct apfs_mount {struct apfs_wmount *am_w;};
static uint64_t now;static bool held=true,spin;static unsigned mode,sleeps,unlocks;
static void clock_interval_to_deadline(unsigned n,unsigned scale,uint64_t*p){*p=now+n*scale;}
static uint64_t mach_absolute_time(void){return now;}
static void lck_spin_lock(int*p){assert(!spin);spin=true;}
static void lck_spin_unlock(int*p){assert(spin);spin=false;}
static void apfs_unlock_exclusive(struct apfs_mount*am){assert(held && !spin);held=false;unlocks++;
 if(mode==3){am->am_w->wm_nmap=0;am->am_w->wm_io=0;am->am_w->wm_io_completed++;}
 if(mode==4){am->am_w->wm_nmap=0;am->am_w->wm_io=0;am->am_w->wm_io_error=EIO;}}
static void apfs_lock_exclusive(struct apfs_mount*am){assert(!held && !spin);held=true;}
static int lck_spin_sleep_deadline(int*p,int a,event_t e,int flags,uint64_t deadline){
 assert(spin && !held);sleeps++;struct apfs_wmount*w=(void*)((char*)p-__builtin_offsetof(struct apfs_wmount,wm_spin));
 if(mode==1 || mode==5){now+=500;w->wm_io_completed++;if(mode==1 && sleeps==8)w->wm_io=0;}
 else if(mode==6){assert(!held);now+=1;w->wm_io=0;w->wm_io_completed++;}
 else now=deadline;return 0;}
'''+s[a:b]+'''
int main(void){for(mode=0;mode<=6;mode++){
 struct apfs_wmount w={0};struct apfs_mount am={&w};w.wm_io=1;if(mode==3 || mode==4)w.wm_nmap=1;now=0;held=true;spin=false;sleeps=unlocks=0;int error=-1;
 uint64_t released=apfs_wio_drain(&am,&error);assert(held && !spin && !w.wm_waiting);
 if(mode==0){assert(error==ETIMEDOUT && now==2000 && w.wm_io==1);}
 if(mode==1){assert(!error && now==4000 && w.wm_io_completed==8 && released==4000);}
 if(mode==2){assert(error==ETIMEDOUT);}
 if(mode==3){assert(!error && !sleeps && unlocks==1);}
 if(mode==4){assert(error==EIO && !w.wm_io);}
 if(mode==5){assert(error==ETIMEDOUT && now==30000 && w.wm_io_completed==60);}
 if(mode==6){assert(!error && unlocks==1 && now==1 && w.wm_io_completed==1);}
 }
 mode=0;now=0;held=true;spin=false;struct apfs_wmount w={.wm_nmap=1};w.wm_map[0].left=3;struct apfs_mount am={&w};int e;
 apfs_wio_drain(&am,&e);assert(e==ETIMEDOUT && w.wm_nmap==1 && w.wm_map[0].left==3);
 w.wm_nmap=0;w.wm_io_error=ENOSPC;apfs_wio_drain(&am,&e);assert(e==ENOSPC);return 0;}
''')
 def test_completion_preserves_callback_private_and_errors(self):
  s=SOURCE.read_text();a=s.index('struct apfs_wio_context');b=s.index('/*\n * vnop_strategy',a)
  self.run_c('''
#define kfree_type(t,p) free(p)
typedef void *caddr_t;
struct buf {void*private;int error,resid;uintptr_t data;};typedef struct buf*buf_t;
struct apfs_wmount {unsigned wm_io,wm_waiting,wm_io_completed;int wm_io_error,wm_spin;};
static int wakes,called;
static int buf_error(buf_t b){return b->error;}static int buf_resid(buf_t b){return b->resid;}
static void lck_spin_lock(int*p){}static void lck_spin_unlock(int*p){}
static void wakeup(caddr_t p){wakes++;}
static int private_token,arg_token;
static void previous(buf_t b,void*arg){assert(b->private==&private_token && arg==&arg_token);called++;}
'''+s[a:b]+'''
int main(void){for(unsigned i=0;i<3;i++){
 struct apfs_wmount w={.wm_io=1,.wm_waiting=1};struct buf b={.private=&private_token};
 if(i==1)b.error=ENOSPC;if(i==2)b.resid=4096;
 struct apfs_wio_context*c=calloc(1,sizeof(*c));c->wm=&w;c->next=previous;c->next_arg=&arg_token;
 apfs_wio_done(&b,c);assert(!w.wm_io && w.wm_io_completed==1 && called==(int)i+1 && wakes==(int)i+1);
 assert(w.wm_io_error==(i==1?ENOSPC:i==2?EIO:0));
 }return 0;}
''')
 def test_cluster_wrapper_is_not_device_io(self):
  s=(SOURCE.parent/'apfs_vnops_write.inc').read_text();a=s.index('static int\napfs_vnop_strategy');b=s.index('\nstatic int',a+10)
  self.run_c(r"""
#define B_READ 1
#define B_CLUSTER 2
struct apfs_mount {int am_devvp;};
struct buf {int flags,error,resid;void *upl;};typedef struct buf *buf_t;
struct vnop_strategy_args {buf_t a_bp;};
static struct apfs_mount mount;
#define APFS_VP_MOUNT(vp) (&mount)
static int starts,devices,done;
static int buf_flags(buf_t b){return b->flags;}
static void *buf_vnode(buf_t b){return 0;}
static void *apfs_wtx_of(struct apfs_mount*a){return a;}
static void *buf_upl(buf_t b){return b->upl;}
static int apfs_wio_start(struct apfs_mount*a,buf_t b){starts++;return 0;}
static void buf_seterror(buf_t b,int e){b->error=e;}
static void buf_setresid(buf_t b,int e){b->resid=e;}
static int buf_count(buf_t b){return 4096;}
static void buf_biodone(buf_t b){done++;}
static int buf_strategy(int dev,void*a){devices++;return 0;}
"""+s[a:b]+r"""
int main(void){struct buf b={.upl=&mount};struct vnop_strategy_args a={&b};
 assert(!apfs_vnop_strategy(&a) && !starts && devices==1);
 b.flags=B_CLUSTER;assert(!apfs_vnop_strategy(&a) && starts==1 && devices==2);
 b.flags=B_READ;assert(!apfs_vnop_strategy(&a) && starts==1 && devices==3);
 b.flags=0;b.upl=0;assert(apfs_vnop_strategy(&a)==ENOTSUP && starts==1 && devices==3 && done==1);
 return 0;}
""")
if __name__=='__main__':unittest.main()
