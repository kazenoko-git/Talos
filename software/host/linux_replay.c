/* SPDX-License-Identifier: Apache-2.0
 * Physical Linux spidev replay; no simulated transport is selected here. */
#define _POSIX_C_SOURCE 200809L
#include "talos.h"
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <linux/spi/spidev.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

typedef struct { int fd; uint32_t speed; } port;
static int transfer(void *ctx,const uint8_t *tx,uint8_t *rx,size_t count) {
 port *p=ctx;
 struct spi_ioc_transfer t={0};
 t.tx_buf=(uintptr_t)tx;t.rx_buf=(uintptr_t)rx;t.len=(uint32_t)count;
 t.speed_hz=p->speed;t.bits_per_word=8;
 return ioctl(p->fd,SPI_IOC_MESSAGE(1),&t)==(int)count ? 0 : -1;
}
static void check(int rc,const char *operation) {
 if(rc) { fprintf(stderr,"%s failed: %d\n",operation,rc);exit(1); }
}
static uint64_t little(const uint8_t *p,size_t n) {
 uint64_t v=0;size_t i;for(i=0;i<n;i++)v|=(uint64_t)p[i]<<(8*i);return v;
}
static double now(void) {
 struct timespec t;if(clock_gettime(CLOCK_MONOTONIC,&t))exit(1);
 return t.tv_sec+t.tv_nsec/1e9;
}
int main(int argc,char **argv) {
 port p;talos_device d={0};FILE *image,*vectors;
 uint8_t data[1152],readback[1152],record[138],label,membrane[128];
 uint8_t mode=SPI_MODE_0,bits=8;uint64_t actual;uint16_t seq;
 unsigned episodes=0,steps=0,correct=0;double start,elapsed;
 if(argc<4 || argc>5) {
  fprintf(stderr,"Usage: %s /dev/spidevB.C image.bin expected.bin [speed_hz]\n"
   "Requires a running 40 MHz core, correct voltage translation, and a reset SRAM.\n",argv[0]);return 2;
 }
 p.speed=1000000;
 if(argc==5) {
  char *end;unsigned long speed;errno=0;speed=strtoul(argv[4],&end,10);
  if(errno || *end || !speed || speed>2500000) {fputs("Speed must be 1..2500000 Hz\n",stderr);return 2;}
  p.speed=(uint32_t)speed;
 }
 image=fopen(argv[2],"rb");vectors=fopen(argv[3],"rb");
 if(!image || !vectors) {perror("input");return 1;}
 if(fread(data,1,sizeof data,image)!=sizeof data || fgetc(image)!=EOF) {
  fputs("Expected exactly 1152 image bytes\n",stderr);return 2;
 }
 fclose(image);
 p.fd=open(argv[1],O_RDWR);if(p.fd<0) {perror("spidev");return 1;}
 if(ioctl(p.fd,SPI_IOC_WR_MODE,&mode)<0 || ioctl(p.fd,SPI_IOC_WR_BITS_PER_WORD,&bits)<0 ||
    ioctl(p.fd,SPI_IOC_WR_MAX_SPEED_HZ,&p.speed)<0) {perror("SPI settings");return 1;}
 d.context=&p;d.transfer=transfer;d.poll_limit=100000;
 check(talos_init(&d),"identify");
 if(d.neurons!=64 || d.fanin!=8) {fputs("Requires 64x8\n",stderr);return 1;}
 check(talos_write_memory(&d,0,data,sizeof data),"upload");
 check(talos_read_memory(&d,0,readback,sizeof readback),"readback");
 if(memcmp(data,readback,sizeof data)) {fputs("Image readback differs\n",stderr);return 1;}
 start=now();
 while(fread(&label,1,1,vectors)==1) {
  unsigned step;check(talos_clear(&d),"clear");
  for(step=0;step<73;step++) {
   if(fread(record,1,sizeof record,vectors)!=sizeof record) {fputs("Truncated episode\n",stderr);return 1;}
   check(talos_start(&d,(uint16_t)little(record,2)),"start");
   check(talos_wait(&d),"wait");check(talos_result(&d,&actual,&seq),"result");
   if(actual!=little(record+2,8)) {
    fprintf(stderr,"Spike mismatch at episode %u step %u\n",episodes,step);return 1;
   }
   check(talos_read_memory(&d,1024,membrane,sizeof membrane),"membrane read");
   if(memcmp(membrane,record+10,sizeof membrane)) {
    fprintf(stderr,"Membrane mismatch at episode %u step %u\n",episodes,step);return 1;
   }
   steps++;
  }
  correct+=(actual>>63)==label;episodes++;
 }
 if(ferror(vectors) || !episodes) {fputs("Missing or unreadable episodes\n",stderr);return 1;}
 elapsed=now()-start;
 printf("{\"episodes\":%u,\"steps\":%u,\"correct\":%u,\"exact_spikes\":true,"
        "\"exact_membranes\":true,\"seconds\":%.6f,\"scope\":\"diagnostic replay including membrane reads\"}\n",
        episodes,steps,correct,elapsed);
 fclose(vectors);close(p.fd);return 0;
}
