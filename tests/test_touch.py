"""Host fault injection of the production touch parser and GPI hand-back logic."""
import subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class Touch(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory();cls.d=Path(cls.temp.name)
  subprocess.run(['python3',ROOT/'tools/prepare-runtime.py','--out',cls.d/'port'],check=True,stdout=subprocess.DEVNULL)
  cls.source=(cls.d/'port/hackios-xnu-kernel/xnu/files/bsd/dev/songyuan/songyuan_touch.c').read_text()
 @classmethod
 def tearDownClass(cls):cls.temp.cleanup()
 def compile_run(self,body):
  p=self.d/'test.c';p.write_text('#include <stdint.h>\n#include <stdbool.h>\n#include <assert.h>\n#include <string.h>\n'+body)
  subprocess.run(['clang','-fsanitize=address,undefined',p,'-o',self.d/'test'],check=True)
  subprocess.run([self.d/'test'],check=True)
 def test_reports(self):
  a=self.source.index('struct sy_contact');b=self.source.index('\nstatic void\nsongyuan_touch_thread',a)
  parser=self.source[a:self.source.index('\n/* Level-low IRQ',a)]+self.source[self.source.index('static void\nsy_touch_report',a):b]
  self.compile_run('''
#define SY_FTS_MAX_TOUCHES 10
#define SY_MAX_X 1200u
#define SY_MAX_Y 2608u
#define ANNIBALE_TOUCH_DOWN 1
#define ANNIBALE_TOUCH_MOVE 2
#define ANNIBALE_TOUCH_UP 3
static unsigned events,kind,finger,x,y;
static void annibale_touch_post(unsigned k,unsigned f,unsigned a,unsigned b){events++;kind=k;finger=f;x=a;y=b;}
'''+parser+'''
int main(void){struct sy_contact c[10]={0};uint8_t r[84]={0};
 r[1]=0x21;r[4]=4;r[5]=175;r[6]=10;r[7]=47;sy_touch_report(c,r);
 assert(events==1 && kind==1 && x==65535 && y==65535 && c[0].down);
 r[4]=0;r[5]=0;r[6]=0;r[7]=0;sy_touch_report(c,r);
 assert(events==2 && kind==2 && x==0 && y==0);
 r[1]=0x2f;sy_touch_report(c,r);assert(events==2 && c[0].down);
 r[1]=0x51;sy_touch_report(c,r);assert(events==2 && c[0].down);
 r[1]=0x20;sy_touch_report(c,r);assert(events==3 && kind==3 && !c[0].down);
 /* Legacy six-byte format, independent IDs, explicit UP then missing-contact UP. */
 memset(r,0,sizeof(r));r[1]=2;r[4]=0x10;r[10]=0x20;sy_touch_report(c,r);
 assert(events==5 && c[1].down && c[2].down);
 r[1]=1;r[2]=0x40;sy_touch_report(c,r);assert(events==7 && !c[1].down && !c[2].down);
 /* All 10 records fit, adversarial report bytes must never index outside contact storage. */
 r[1]=0x2a;memset(r+4,0xff,80);sy_touch_report(c,r);
 for(unsigned f=0;f<256;f++){memset(r,(int)f,sizeof(r));sy_touch_report(c,r);}return 0;}
''')
 def test_quiesce_failures_keep_memory_held(self):
  a=self.source.index('static bool\nsongyuan_touch_cleanup');b=self.source.index('\nbool\nsongyuan_touch_return_safe',a)
  fn=self.source[a:b].replace('__asm__ volatile("dsb sy" ::: "memory");','')
  self.compile_run('''
#define SY_GPI_CH(k) (0x80u*(k))
#define SY_GPI_EV 0x1000u
#define SE_GSI_EVENT_EN 0x5000u
static unsigned sy_smmu=0x2000u,sy_saved_smmu_count,states[3],calls,fail,sync_fail;
static bool sy_stopping,sy_gpi_owned,sy_gpio_active;
#define SY_PIN_CLK 50
#define SY_PIN_CS 51
static void gpio_set(unsigned p,bool v){}
static bool gpio_get(unsigned p){return true;}
static struct {unsigned slot;uint32_t smr,s2cr;} sy_saved_smmu[2];
static unsigned regs[0x6000/4];
static unsigned rd(unsigned a){return regs[a/4];}
static void wr(unsigned a,unsigned v){regs[a/4]=v;}
static unsigned sy_gstate(unsigned a){return states[a==SY_GPI_EV?2:a/0x80u];}
static bool sy_gpi_cmd(unsigned reg,unsigned value,unsigned ctx,unsigned want){
 assert(sy_stopping);if(++calls==fail)return false;
 if(ctx!=SY_GPI_EV)assert(rd(SE_GSI_EVENT_EN)==15); /* completions remain on while stopping channels */
 states[ctx==SY_GPI_EV?2:ctx/0x80u]=want;return true;}
static bool sy_smmu_sync(void){return !sync_fail;}
'''+fn+'''
int main(void){for(unsigned f=0;f<=8;f++){
 memset(regs,0,sizeof(regs));states[0]=states[1]=states[2]=2;calls=0;fail=f;
 sy_gpi_owned=true;sy_stopping=false;sy_saved_smmu_count=1;
 sy_saved_smmu[0].slot=1;sy_saved_smmu[0].smr=42;sy_saved_smmu[0].s2cr=81;
 wr(SE_GSI_EVENT_EN,15);
 bool ok=songyuan_touch_cleanup();assert(ok==(f==0));
 if(f){assert(sy_gpi_owned && sy_saved_smmu_count==1);assert(rd(sy_smmu+0x804)==0);}
 else {assert(!sy_gpi_owned && !sy_saved_smmu_count);assert(rd(sy_smmu+0x804)==42);}
 }
 fail=0;sync_fail=1;sy_gpi_owned=false;sy_saved_smmu_count=1;
 assert(!songyuan_touch_cleanup() && sy_saved_smmu_count==1);
 sync_fail=0;assert(songyuan_touch_cleanup() && !sy_saved_smmu_count);
 return 0;}
''')
 def test_smmu_never_borrows_ufs_context(self):
  a=self.source.index('static bool\nsy_smmu_setup');b=self.source.index('\nstatic bool\nsy_gpi_init',a)
  self.compile_run('''
static unsigned sy_smmu=0,sy_saved_smmu_count;static uint32_t regs[1024];
static struct {unsigned slot;uint32_t smr,s2cr;} sy_saved_smmu[2];
static unsigned rd(unsigned a){return regs[a/4];}static void wr(unsigned a,unsigned v){regs[a/4]=v;}
static bool sy_smmu_sync(void){return true;}
'''+self.source[a:b]+'''
int main(void){
 regs[0]=1u<<10;regs[0x20/4]=2;assert(sy_smmu_setup());assert(sy_saved_smmu_count==2);
 assert((regs[0xc00/4]>>16)==1 && (regs[0xc04/4]>>16)==1);
 memset(regs,0,sizeof(regs));sy_saved_smmu_count=0;regs[0]=1u<<10;regs[0x20/4]=2;
 regs[0x800/4]=0x80000536u;regs[0xc00/4]=7; /* translated CB7: not physical-address compatible */
 assert(!sy_smmu_setup() && sy_saved_smmu_count==0 && regs[0xc00/4]==7);
 regs[0]=0;assert(!sy_smmu_setup()); /* unmatched bypass does not override an explicit translated match */
 regs[0xc00/4]=1u<<16;assert(sy_smmu_setup() && sy_saved_smmu_count==0);
 regs[0]=1;assert(!sy_smmu_setup());return 0;}
''')
 def test_gpio_spi_wire_order_without_dma(self):
  a=self.source.index('static bool\nsy_gpio_spi');b=self.source.index('\nstatic bool\nsy_spi_transfer',a)
  self.compile_run('''
#define SY_PIN_CS 51
#define SY_PIN_CLK 50
#define SY_PIN_MOSI 49
#define SY_PIN_MISO 48
static bool sy_stopping,sy_gpio_active=true,clk,cs=true;
static unsigned writes,bit,mosi;static uint8_t response=0xa6;
static void sleep_us(unsigned n){}
static void gpio_set(unsigned p,bool v){if(p==SY_PIN_CS)cs=v;else if(p==SY_PIN_CLK)clk=v;else{assert(p==SY_PIN_MOSI);mosi=(mosi<<1)|v;writes++;}}
static bool gpio_get(unsigned p){if(p==SY_PIN_MISO && clk){assert(!cs);bool v=(response>>(7-bit%8))&1;bit++;return v;}return false;}
'''+self.source[a:b]+'''
int main(void){uint8_t tx[2]={0x81,0x42},rx[2]={0};
 assert(sy_gpio_spi(tx,rx,2));assert(rx[0]==0xa6 && rx[1]==0xa6);
 assert(writes==16 && (mosi&0xffff)==0x8142 && cs && !clk);
 bit=writes=mosi=0;assert(sy_gpio_spi(0,rx,1));assert(mosi==255 && rx[0]==0xa6);
 sy_stopping=true;writes=0;assert(!sy_gpio_spi(tx,rx,2) && writes==0);
 sy_stopping=false;assert(!sy_gpio_spi(tx,rx,0));assert(!sy_gpio_spi(tx,rx,4097));
 sy_gpio_active=false;assert(!sy_gpio_spi(tx,rx,2));return 0;}
''')
if __name__=='__main__':unittest.main()
