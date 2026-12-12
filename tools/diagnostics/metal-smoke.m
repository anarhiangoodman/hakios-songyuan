#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <stdio.h>
int main(void) { @autoreleasepool {
 Boolean valid=false; Boolean compression=CFPreferencesGetAppBooleanValue(CFSTR("CAEnableIOSurfaceCompression"),kCFPreferencesCurrentApplication,&valid);
 printf("songyuan Metal smoke: CA compression valid=%u value=%u\n",valid,compression);
 id<MTLDevice> d=MTLCreateSystemDefaultDevice();
 if (!d) { printf("songyuan Metal smoke: NO DEVICE\n"); return 1; }
 printf("songyuan Metal smoke: device=%s\n",[[d name] UTF8String]);
 id<MTLCommandQueue> q=[d newCommandQueue];
 id<MTLBuffer> b=[d newBufferWithLength:4096 options:MTLResourceStorageModeShared];
 if (!q || !b) { printf("songyuan Metal smoke: resource FAIL\n"); return 2; }
 memset([b contents],0,4096);
 id<MTLCommandBuffer> c=[q commandBuffer]; id<MTLBlitCommandEncoder> e=[c blitCommandEncoder];
 [e fillBuffer:b range:NSMakeRange(0,4096) value:0x5a]; [e endEncoding]; [c commit]; [c waitUntilCompleted];
 BOOL good=[c status]==MTLCommandBufferStatusCompleted;
 for (unsigned i=0;i<4096;i++) if (((unsigned char *)[b contents])[i]!=0x5a) good=NO;
 printf("songyuan Metal smoke: fill/readback %s status=%lu error=%s\n",good?"PASS":"FAIL",(unsigned long)[c status],[[[c error] description] UTF8String]);
 return good?0:3;
}}
