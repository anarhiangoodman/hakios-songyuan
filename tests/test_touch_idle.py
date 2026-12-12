import pathlib,subprocess,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class TouchIdle(unittest.TestCase):
 def test_idle_watchdog_and_active_contact_keep_reports(self):
  s=(ROOT/'hackios-xnu-kernel/xnu/files/bsd/dev/songyuan/songyuan_touch.c').read_text()
  a=s.index('static bool\nsy_touch_read_due');b=s.index('static void\nsy_touch_poll_wait',a)
  body='#include <stdbool.h>\n#include <stdint.h>\n#include <assert.h>\n'+s[a:b]+'''
int main(void){unsigned reads=0;uint64_t last=0;
 for(uint64_t now=0;now<=1000;now+=4)if(sy_touch_read_due(false,false,now,last,250)){last=now;reads++;}
 assert(reads==3); /* <=4 watchdog reads/s, rather than 250 full SPI transfers/s */
 assert(sy_touch_read_due(true,false,17,16,250));
 assert(sy_touch_read_due(false,true,20,16,250));
 assert(!sy_touch_read_due(false,false,20,16,250));
 assert(sy_touch_read_due(false,false,266,16,250));return 0;}
'''
  with tempfile.TemporaryDirectory() as td:
   p=pathlib.Path(td);(p/'t.c').write_text(body);subprocess.run(['clang','-fsanitize=address,undefined',p/'t.c','-o',p/'t'],check=True);subprocess.run([p/'t'],check=True)
if __name__=='__main__':unittest.main()
