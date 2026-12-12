"""Compile actual loader root_windows with simulated EFI block media; no device access."""
import subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class SplitWindows(unittest.TestCase):
 def test_media_geometry_and_write_gate(self):
  src=(ROOT/'hackios-xnu-kernel/xnuloader/loader_03_ufs_block_watch.inc').read_text();a=src.index('static void root_windows');b=src.index('\nstatic int block_enabled',a)
  header=ROOT/'hackios-xnu-kernel/xnuloader/shngroot.h'
  pre='''#include <stdint.h>
#include <string.h>
#include <assert.h>
#include <stdbool.h>
#define BLOCK_MAX_PARTS 160
#define EFI_ERROR(s) ((s)!=0)
#define print(...) ((void)0)
typedef uint16_t char16;
typedef struct {unsigned block_size;uint64_t last_block;bool read_only;} media;
typedef struct {media *media;} efi_block_io;
static media rm={4096,4194303,0},dm={4096,8388607,0};
static efi_block_io root={&rm},data={&dm};
struct loader_block_part {char name[36];unsigned block_size;uint64_t blocks;unsigned unit,lun;};
static struct {unsigned parts,write_part_plus_one,write_first;struct loader_block_part part[160];} block_shared;
static efi_block_io *block_bios[160];static uint8_t block_window[160];static uint64_t block_window_offset[160];
static unsigned absent,read_error,bad_geometry;
static uint8_t manifest[4096];
static efi_block_io *find_partition_named(const char16 *s,unsigned len){if(s[0]=='u')return 0;return len==7?&root:(absent?0:&data);}
static int root_read(efi_block_io *bio,uint64_t off,uint64_t len,uint8_t*out){
 memset(out,0,len);if(read_error)return 1;
 if(bio==&root && off==0){memcpy(out,manifest,4096);return 0;}
 memcpy(out+32,"NXSB",4);uint32_t bs=4096;uint64_t blocks=bad_geometry?4194304:8388608;
 memcpy(out+36,&bs,4);memcpy(out+40,&blocks,8);return 0;}
'''
  main='''static void put32(unsigned off,uint32_t v){memcpy(manifest+off,&v,4);}static void put64(unsigned off,uint64_t v){memcpy(manifest+off,&v,8);}
static void reset(void){memset(&block_shared,0,sizeof(block_shared));memset(block_window,0,sizeof(block_window));block_shared.parts=1;strcpy(block_shared.part[0].name,"darwin_var");block_shared.part[0].block_size=4096;block_shared.part[0].blocks=8388608;block_bios[0]=&data;}
int main(void){memcpy(manifest,"SHNGROOT",8);put32(8,2);put32(12,4);put64(16,8<<20);
 const char *names[]={"OS","SystemOS","OS.vroot","SystemOS.vroot"};
 for(unsigned i=0;i<4;i++){unsigned o=24+128*i;strcpy((char*)manifest+o,names[i]);put64(o+32,(i+1)<<20);put64(o+40,4096);put32(o+48,i<2?512:4096);put32(o+52,i<2?1:3);}
 sr_sha256(manifest,4064,manifest+4064);
 reset();root_windows();assert(block_shared.parts==3 && block_shared.write_part_plus_one==1 && block_window[0]==2 && block_window_offset[0]==0);
 absent=1;reset();root_windows();assert(!block_shared.write_part_plus_one);absent=0;
 bad_geometry=1;reset();root_windows();assert(!block_shared.write_part_plus_one);bad_geometry=0;
 dm.read_only=true;reset();root_windows();assert(!block_shared.write_part_plus_one);dm.read_only=false;
 rm.last_block--;reset();root_windows();assert(block_shared.parts==1 && !block_shared.write_part_plus_one);rm.last_block++;
 read_error=1;reset();root_windows();assert(block_shared.parts==1 && !block_shared.write_part_plus_one);return 0;}
'''
  with tempfile.TemporaryDirectory() as t:
   d=Path(t);(d/'t.c').write_text(pre+'\n#include "'+str(header)+'"\n'+src[a:b]+main)
   subprocess.run(['clang','-fshort-wchar','-fsanitize=address,undefined',d/'t.c','-o',d/'t'],check=True)
   subprocess.run([d/'t'],check=True)
if __name__=='__main__':unittest.main()
