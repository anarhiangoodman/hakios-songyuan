/* Bounded on-device APFS exercise. Only creates files in its own fresh scratch directory. */
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#define BYTES (1u<<20)
#define THREADS 4
#define ITERATIONS 32
#define PREFIX "/private/var/tmp/songyuan-apfs-test-"
static char directory[256];
static atomic_int failures;
static void fail(const char *what){fprintf(stderr,"APFS_TEST FAIL %s: %s\n",what,strerror(errno));atomic_fetch_add(&failures,1);}
static void *worker(void *argument){
 unsigned id=(unsigned)(uintptr_t)argument;char path[320],final[320];
 snprintf(path,sizeof(path),"%s/file%u.tmp",directory,id);snprintf(final,sizeof(final),"%s/file%u.dat",directory,id);
 unsigned char *expected=calloc(1,BYTES),*check=malloc(BYTES),block[65536];
 int fd=open(path,O_CREAT|O_EXCL|O_RDWR,0600);
 if(!expected||!check||fd<0){fail("create");goto out;}
 if(ftruncate(fd,BYTES)){fail("truncate");goto out;}
 for(unsigned i=0;i<ITERATIONS;i++){
  size_t count=512+(i*997)%65024,off=(i*7919+id*512)%(BYTES-65536);
  for(size_t j=0;j<count;j++)block[j]=(unsigned char)(id*71+i*17+j);
  if(pwrite(fd,block,count,off)!=(ssize_t)count){fail("pwrite");goto out;}
  memcpy(expected+off,block,count);
  if(fsync(fd)){fail("fsync");goto out;}
  if(i%8==7 && fcntl(fd,F_FULLFSYNC)){fail("fullfsync");goto out;}
 }
 void *mapped=mmap(NULL,32768,PROT_READ|PROT_WRITE,MAP_SHARED,fd,16384);
 if(mapped==MAP_FAILED){fail("mmap");goto out;}
 memset(mapped,0x40+id,32768);memset(expected+16384,0x40+id,32768);
 if(msync(mapped,32768,MS_SYNC)){fail("msync");munmap(mapped,32768);goto out;}
 if(munmap(mapped,32768)||fcntl(fd,F_FULLFSYNC)){fail("mmap fullfsync");goto out;}
 if(close(fd)){fd=-1;fail("close");goto out;}fd=-1;
 if(rename(path,final)){fail("rename");goto out;}
 fd=open(final,O_RDONLY);
 if(fd<0||pread(fd,check,BYTES,0)!=BYTES||memcmp(expected,check,BYTES)){errno=EIO;fail("readback");goto out;}
 if(unlink(final)){fail("unlink");goto out;}
 fprintf(stderr,"APFS_TEST worker %u PASS (32 fsync, 5 fullfsync, mmap, rename, readback, unlink)\n",id);
 out:if(fd>=0)close(fd);free(expected);free(check);return NULL;
}
static int marker(int verify){
 char path[320];unsigned char expected[16384],actual[16384];snprintf(path,sizeof(path),"%s/persist.bin",directory);
 for(unsigned i=0;i<sizeof(expected);i++)expected[i]=(unsigned char)(i*73+(i>>7)+19);
 int fd=open(path,verify?O_RDONLY:O_CREAT|O_EXCL|O_RDWR,0600);
 if(fd<0){fail("marker open");return 1;}
 if(!verify && (write(fd,expected,sizeof(expected))!=sizeof(expected)||fcntl(fd,F_FULLFSYNC))){fail("marker write");close(fd);return 1;}
 if(pread(fd,actual,sizeof(actual),0)!=sizeof(actual)||memcmp(expected,actual,sizeof(actual))){errno=EIO;fail("marker read");close(fd);return 1;}
 close(fd);fprintf(stderr,"APFS_TEST marker %s PASS %s\n",verify?"persistent verification":"created",path);return 0;
}
int main(int argc,char**argv){
 if(argc==3 && !strcmp(argv[1],"--verify")){
  if(strncmp(argv[2],PREFIX,strlen(PREFIX))||strstr(argv[2],"..")||strlen(argv[2])>=sizeof(directory))return 2;
  snprintf(directory,sizeof(directory),"%s",argv[2]);return marker(1);
 }
 if(argc!=1)return 2;
 snprintf(directory,sizeof(directory),PREFIX"%d",getpid());
 if(mkdir(directory,0700)){fail("scratch directory");return 1;}
 pthread_t threads[THREADS];unsigned started=0;
 for(unsigned i=0;i<THREADS;i++){int e=pthread_create(&threads[i],NULL,worker,(void*)(uintptr_t)i);if(e){errno=e;fail("thread");break;}started++;}
 for(unsigned i=0;i<started;i++)pthread_join(threads[i],NULL);
 if(atomic_load(&failures)||marker(0))return 1;
 fprintf(stderr,"APFS_TEST ALL PASS directory=%s\n",directory);return 0;
}
