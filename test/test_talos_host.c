/* SPDX-License-Identifier: Apache-2.0
 * Test-only register/byte-memory model for the portable host driver. */
#include <assert.h>
#include <string.h>
#include "../software/host/talos.h"
typedef struct {uint8_t regs[128],mem[131072];int fail;} model;
static int transfer(void *ctx,const uint8_t *tx,uint8_t *rx,size_t n){
 model *m=(model *)ctx;size_t i;uint8_t reg=(uint8_t)(tx[0]&127);
 if(m->fail)return -1;
 memset(rx,0,n);
 if(tx[0]&128){for(i=1;i<n;i++)rx[i]=m->regs[(reg+i-1)&127];}
 else {
  uint8_t old_status=m->regs[0];
  assert(n==2);m->regs[reg]=tx[1];
  if(reg==0){
   if(tx[1]==8)m->regs[0]=old_status&4;
   if(tx[1]==2)m->regs[0]=4;
   if(tx[1]==1)m->regs[0]=12;
  }
  if(reg==0x24){
   uint32_t a=(uint32_t)m->regs[0x20]|((uint32_t)m->regs[0x21]<<8)|((uint32_t)m->regs[0x22]<<16);
   if(tx[1]==2)m->mem[a]=m->regs[0x23];else m->regs[0x23]=m->mem[a];
   m->regs[0]|=16;
  }
 }
 return 0;
}
int main(void){
 model m;talos_device d;uint64_t spikes;uint16_t seq;uint8_t val;
 memset(&m,0,sizeof m);memset(&d,0,sizeof d);
 d.context=&m;d.transfer=transfer;d.poll_limit=3;
 m.regs[6]=32;m.regs[7]=8;m.regs[0x25]=0x21;
 assert(talos_init(&d)==0 && d.neurons==32 && d.fanin==8);
 assert(talos_start(&d,1)==TALOS_NOT_READY);
 assert(talos_clear(&d)==0);
 val=0xa5;assert(talos_write_memory(&d,0x1ffff,&val,1)==0);
 val=0;assert(talos_read_memory(&d,0x1ffff,&val,1)==0 && val==0xa5);
 assert(!(m.regs[0]&16));
 assert(talos_write_memory(&d,0x1ffff,&val,2)==TALOS_ARGUMENT);
 assert(talos_start(&d,0x1234)==0 && m.regs[1]==0x34 && m.regs[2]==0x12);
 assert(talos_start(&d,1)==TALOS_BUSY);
 m.regs[8]=0xef;m.regs[9]=0xbe;m.regs[10]=0xad;m.regs[11]=0xde;
 m.regs[4]=0x34;m.regs[5]=0x12;
 assert(talos_result(&d,&spikes,&seq)==0 && spikes==UINT64_C(0xdeadbeef) && seq==0x1234);
 m.regs[0]=1;assert(talos_wait(&d)==TALOS_TIMEOUT);
 m.regs[0]=0x40;assert(talos_wait(&d)==TALOS_HW);
 m.fail=1;assert(talos_status(&d,&val)==TALOS_IO);
 return 0;
}
