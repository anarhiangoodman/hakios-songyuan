#!/usr/bin/env python3
"""Execute the patched command gate itself, with firmware side effects stubbed."""
import importlib.util, pathlib, subprocess, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('prepare',ROOT/'tools/prepare-loader.py');PREP=importlib.util.module_from_spec(spec);spec.loader.exec_module(PREP)
class Gate(unittest.TestCase):
    def test_gate_and_reset_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            d=pathlib.Path(temp);PREP.prepare(d/'source')
            s=(d/'source/xnuloader/loader_06_usb_entry.inc').read_text();a=s.index('#ifdef SONGYUAN_STAGE1',s.index('fb_command(char *cmd)'));b=s.index('#endif',a)
            body=s[a:b+6]
            prefix=r'''
#include <stdint.h>
#include <string.h>
#include <assert.h>
static int dispatched, reset_count, firmware_fault;
static char reply[8];
static int str_eq(const char*a,const char*b){return strcmp(a,b)==0;}
static int starts_with(const char*a,const char*b){return strncmp(a,b,strlen(b))==0;}
static void fb_reply(const char*c,const char*text){(void)text;strcpy(reply,c);}
static int64_t psci_reset_attempt(void){reset_count++;return -1;}
static void set_result(const char*s,uint64_t a,uint64_t b){(void)s;(void)a;(void)b;}
static void gate(char *cmd) {
'''
            suffix=r'''
dispatched++;
}
int main(void){
 const char *denied[]={"oem probe","flash:boot_a","erase:userdata","set_active:a","download:00000010","oem run","oem sh rm /x","oem logwrite","oem screenshot extra","uploadx","reboot-bootloader"};
 for(unsigned i=0;i<sizeof(denied)/sizeof(denied[0]);i++){
  dispatched=0;reply[0]=0;gate((char*)denied[i]);assert(!dispatched);assert(strcmp(reply,"FAIL")==0);assert(!reset_count);
 }
 const char *allowed[]={"getvar:product","oem log","oem screenshot","upload"};
 for(unsigned i=0;i<sizeof(allowed)/sizeof(allowed[0]);i++){dispatched=0;gate((char*)allowed[i]);assert(dispatched==1);}
 dispatched=0;gate("getvar:songyuan-stage");assert(!dispatched);assert(strcmp(reply,"OKAY")==0);
 gate("reboot");assert(reset_count==1);assert(firmware_fault==1);assert(!dispatched);
 return 0;
}
'''
            (d/'test.c').write_text(prefix+body+suffix)
            subprocess.run(['cc','-DSONGYUAN_STAGE1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',str(d/'test.c'),'-o',str(d/'test')],check=True)
            subprocess.run([str(d/'test')],check=True)
    def test_runtime_inbox_gate(self):
        source=(ROOT/'hackios-xnu-kernel/xnuloader/loader_06_usb_entry.inc').read_text()
        a=source.index('#ifdef SONGYUAN_PORT',source.index('fb_command(char *cmd)'))
        b=source.index('#endif',a)+len('#endif')
        harness=r'''#include <stdint.h>
#include <string.h>
#include <assert.h>
static int live,firmware_fault,dispatched;
static char reply[8];
static int str_eq(const char*a,const char*b){return !strcmp(a,b);}
static int starts_with(const char*a,const char*b){return !strncmp(a,b,strlen(b));}
static void fb_reply(const char*a,const char*b){(void)b;strcpy(reply,a);}
static void psci_reset_attempt(void){}
static void gate(char *cmd){
'''+source[a:b]+r'''
 dispatched++;
}
int main(void){
 for(live=0;live<2;live++)for(firmware_fault=0;firmware_fault<2;firmware_fault++){
  dispatched=0;gate("oem push");assert(dispatched==(live && !firmware_fault));
  const char *denied[]={"oem push extra","oem pushx","flash:boot","erase:userdata","set_active:a","oem recovery"};
  for(unsigned i=0;i<sizeof(denied)/sizeof(*denied);i++){
   dispatched=0;gate((char*)denied[i]);assert(!dispatched && !strcmp(reply,"FAIL"));
  }
 }
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as temp:
            d=pathlib.Path(temp);(d/'test.c').write_text(harness)
            subprocess.run(['cc','-DSONGYUAN_PORT','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',d/'test.c','-o',d/'test'],check=True)
            subprocess.run([d/'test'],check=True)
if __name__=='__main__':unittest.main()
