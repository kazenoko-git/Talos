/* SPDX-License-Identifier: Apache-2.0 */
#include "talos.h"
static int read_regs(talos_device *d,uint8_t reg,uint8_t *value,size_t n) {
 uint8_t tx[9]={0},rx[9]={0};size_t i;
 if(!d || !d->transfer || !value || n==0 || n>8 || reg+n>128) return TALOS_ARGUMENT;
 tx[0]=(uint8_t)(0x80u|reg);
 if(d->transfer(d->context,tx,rx,n+1))return TALOS_IO;
 for(i=0;i<n;i++)value[i]=rx[i+1];
 return TALOS_OK;
}
static int write_reg(talos_device *d,uint8_t reg,uint8_t value) {
 uint8_t tx[2]={reg,value},rx[2];
 if(!d || !d->transfer || reg>=128)return TALOS_ARGUMENT;
 return d->transfer(d->context,tx,rx,2)?TALOS_IO:TALOS_OK;
}
int talos_status(talos_device *d,uint8_t *s){return read_regs(d,0,s,1);}
int talos_wait(talos_device *d){
 uint32_t i;uint8_t s;int rc;
 if(!d)return TALOS_ARGUMENT;
 for(i=0;i<d->poll_limit;i++){
  rc=talos_status(d,&s);if(rc)return rc;
  if(s&0x60)return TALOS_HW;
  if(!(s&3))return TALOS_OK;
 }
 return TALOS_TIMEOUT;
}
int talos_init(talos_device *d){
 uint8_t caps[2],version;int rc;
 rc=read_regs(d,6,caps,2);if(rc)return rc;
 rc=read_regs(d,0x25,&version,1);if(rc)return rc;
 if(version!=0x21 || (caps[0]!=32 && caps[0]!=64) || (caps[1]!=8 && caps[1]!=16))return TALOS_HW;
 d->neurons=caps[0];d->fanin=caps[1];
 if(!d->poll_limit)d->poll_limit=10000;
 return TALOS_OK;
}
int talos_clear(talos_device *d){
 uint8_t s;int rc=talos_status(d,&s);if(rc)return rc;
 if(s&3)return TALOS_BUSY;
 rc=write_reg(d,0,8);if(rc)return rc;
 rc=write_reg(d,0,2);if(rc)return rc;
 return talos_wait(d);
}
int talos_abort(talos_device *d){return write_reg(d,0,4);}
int talos_start(talos_device *d,uint16_t events){
 uint8_t s;int rc=talos_status(d,&s);if(rc)return rc;
 if(s&0x60)return TALOS_HW;
 if(s&0x0b)return TALOS_BUSY;
 if(!(s&4))return TALOS_NOT_READY;
 rc=write_reg(d,1,(uint8_t)events);if(rc)return rc;
 rc=write_reg(d,2,(uint8_t)(events>>8));if(rc)return rc;
 return write_reg(d,0,1);
}
int talos_result(talos_device *d,uint64_t *spikes,uint16_t *sequence){
 uint8_t s,bytes[8],seq[2];size_t i;uint64_t out=0;int rc;
 if(!d || !spikes || !sequence)return TALOS_ARGUMENT;
 rc=talos_status(d,&s);if(rc)return rc;
 if(s&0x60)return TALOS_HW;
 if(!(s&8))return TALOS_NOT_READY;
 if(d->neurons!=32 && d->neurons!=64)return TALOS_ARGUMENT;
 rc=read_regs(d,8,bytes,d->neurons/8);if(rc)return rc;
 rc=read_regs(d,4,seq,2);if(rc)return rc;
 for(i=0;i<d->neurons/8;i++)out|=(uint64_t)bytes[i]<<(8*i);
 *spikes=out;*sequence=(uint16_t)(seq[0]|((uint16_t)seq[1]<<8));
 return write_reg(d,0,8);
}
static int address_set(talos_device *d,uint32_t addr){
 int rc=write_reg(d,0x20,(uint8_t)addr);if(rc)return rc;
 rc=write_reg(d,0x21,(uint8_t)(addr>>8));if(rc)return rc;
 return write_reg(d,0x22,(uint8_t)(addr>>16));
}
static int memory_ready(talos_device *d,uint32_t addr,size_t len){
 uint8_t s;int rc;
 if(addr>=131072 || len>131072-addr)return TALOS_ARGUMENT;
 rc=talos_status(d,&s);if(rc)return rc;
 if(s&0x60)return TALOS_HW;
 return (s&0x0b)?TALOS_BUSY:TALOS_OK;
}
int talos_write_memory(talos_device *d,uint32_t addr,const uint8_t *data,size_t len){
 size_t i;int rc;if(!data && len)return TALOS_ARGUMENT;
 rc=memory_ready(d,addr,len);if(rc)return rc;
 for(i=0;i<len;i++){
  rc=address_set(d,addr+(uint32_t)i);if(rc)return rc;
  rc=write_reg(d,0x23,data[i]);if(rc)return rc;
  rc=write_reg(d,0x24,2);if(rc)return rc;
  rc=talos_wait(d);if(rc)return rc;
 }
 return len ? write_reg(d,0,8) : TALOS_OK;
}
int talos_read_memory(talos_device *d,uint32_t addr,uint8_t *data,size_t len){
 size_t i;int rc;if(!data && len)return TALOS_ARGUMENT;
 rc=memory_ready(d,addr,len);if(rc)return rc;
 for(i=0;i<len;i++){
  rc=address_set(d,addr+(uint32_t)i);if(rc)return rc;
  rc=write_reg(d,0x24,1);if(rc)return rc;
  rc=talos_wait(d);if(rc)return rc;
  rc=read_regs(d,0x23,&data[i],1);if(rc)return rc;
 }
 return len ? write_reg(d,0,8) : TALOS_OK;
}
