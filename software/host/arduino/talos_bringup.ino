// SPDX-License-Identifier: Apache-2.0
// Physical SPI bring-up; power/reset/project selection are board-specific.
#include <SPI.h>
#if defined(__AVR__)
#include <avr/pgmspace.h>
#else
#include <pgmspace.h>
#endif
#include "talos.h"
#include "shared64x8.h"

static const uint8_t CS_PIN = SS;
static talos_device device = {};
static int transfer(void *, const uint8_t *tx, uint8_t *rx, size_t count) {
  SPI.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE0));
  digitalWrite(CS_PIN, LOW);
  delayMicroseconds(1);
  for (size_t i = 0; i < count; ++i) rx[i] = SPI.transfer(tx[i]);
  delayMicroseconds(1);
  digitalWrite(CS_PIN, HIGH);
  delayMicroseconds(1);
  SPI.endTransaction();
  return 0; // Physical SRAM readback detects corruption; SPI has no ACK.
}
static bool check(int result) {
  if (!result) return true;
  Serial.print("Talos error: "); Serial.println(result);
  return false;
}
void setup() {
  Serial.begin(115200);
  pinMode(CS_PIN, OUTPUT); digitalWrite(CS_PIN, HIGH); SPI.begin();
  device.transfer = transfer; device.poll_limit = 10000;
  if (!check(talos_init(&device))) return;
  if (device.neurons != 64 || device.fanin != 8) { Serial.println("Requires 64x8"); return; }
  for (uint16_t i = 0; i < sizeof(shared64x8); ++i) {
    uint8_t value = pgm_read_byte(shared64x8 + i), actual;
    if (!check(talos_write_memory(&device, i, &value, 1))) return;
    if (!check(talos_read_memory(&device, i, &actual, 1))) return;
    if (actual != value) { Serial.println("Image readback mismatch"); return; }
  }
  if (!check(talos_clear(&device))) return;
  Serial.println("64x8 image uploaded and verified");
  for (uint8_t frame = 0; frame < 8; ++frame) {
    uint64_t spikes; uint16_t sequence;
    if (!check(talos_start(&device, (uint16_t)1 << frame))) return;
    if (!check(talos_wait(&device))) return;
    if (!check(talos_result(&device, &spikes, &sequence))) return;
    Serial.print("Spikes: ");
    for (int8_t i = 7; i >= 0; --i) {
      uint8_t byte = (uint8_t)(spikes >> (8 * i));
      if (byte < 16) Serial.print('0');
      Serial.print(byte, HEX);
    }
    Serial.println();
  }
}
void loop() {}
