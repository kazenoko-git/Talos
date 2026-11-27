/* SPDX-License-Identifier: Apache-2.0 */
#ifndef TALOS_H
#define TALOS_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Callback holds CS low for the complete buffer, transfers mode-0 MSB-first,
 * then raises CS. Return 0 on success. Respect the documented SCK pulse limits. */
typedef int (*talos_spi_transfer)(void *,const uint8_t *,uint8_t *,size_t);
typedef struct {
 void *context;
 talos_spi_transfer transfer;
 uint32_t poll_limit;
 uint8_t neurons,fanin;
} talos_device;
enum { TALOS_OK=0,TALOS_IO=-1,TALOS_BUSY=-2,TALOS_NOT_READY=-3,
       TALOS_HW=-4,TALOS_TIMEOUT=-5,TALOS_ARGUMENT=-6 };
int talos_init(talos_device *d);
int talos_status(talos_device *d,uint8_t *status);
int talos_wait(talos_device *d);
int talos_clear(talos_device *d);
int talos_abort(talos_device *d);
int talos_start(talos_device *d,uint16_t events);
int talos_result(talos_device *d,uint64_t *spikes,uint16_t *sequence);
int talos_write_memory(talos_device *d,uint32_t address,const uint8_t *data,size_t length);
int talos_read_memory(talos_device *d,uint32_t address,uint8_t *data,size_t length);
#ifdef __cplusplus
}
#endif
#endif
