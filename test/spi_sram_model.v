/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`timescale 1ns / 1ps
// Test-only mode-0 byte/sequential SRAM model; not synthesizable ASIC source.
module spi_sram_model (
    input wire sck,
    cs_n,
    mosi,
    output reg miso,
    input wire [3:0] qout,
    qoe,
    output reg [3:0] qin
);
  reg [7:0] mem[0:131071];
  reg [7:0] rx, cmd, tx;
  reg [23:0] addr;
  integer bit_count;
  reg sequential = 0, quad = 0;
  reg [7:0] quad_byte;
  // Keep bus mode across ASIC reset. Change it only on a complete command.
  always @(posedge cs_n) begin
    if (!quad && bit_count == 8 && cmd == 8'h38) quad = 1;
    else if (quad && bit_count == 2 && cmd == 8'hff) quad = 0;
  end
  initial begin
    miso = 0;
    bit_count = 0;
    rx = 0;
    cmd = 0;
    addr = 0;
    tx = 0;
  end
  always @(negedge cs_n) begin
    bit_count = 0;
    rx = 0;
    cmd = 0;
    addr = 0;
    tx = 0;
    miso = 0;
  end
  always @(posedge sck)
    if (!cs_n) begin
      if (quad) begin
        if (bit_count < 2) begin
          if (qoe !== 4'hf) $fatal(1, "SQI command bus not driven");
          rx = {rx[3:0], qout};
          if (bit_count == 1) cmd = rx;
        end else if (bit_count < 8) begin
          if (qoe !== 4'hf) $fatal(1, "SQI address bus not driven");
          addr = {addr[19:0], qout};
        end else if (cmd == 8'h02) begin
          if (qoe !== 4'hf) $fatal(1, "SQI write bus not driven");
          quad_byte = {quad_byte[3:0], qout};
          if (bit_count % 2 == 1) begin
            mem[addr[16:0]] = quad_byte;
            if (sequential) addr = addr + 1'b1;
          end
        end else if (cmd == 8'h03) begin
          if (qoe !== 4'h0) $fatal(1, "SQI read bus contention");
          if (bit_count >= 10 && bit_count % 2 == 1 && sequential) addr = addr + 1'b1;
        end
      end else if (bit_count < 8) begin
        rx = {rx[6:0], mosi};
        if (bit_count == 7) cmd = rx;
      end else if (cmd == 8'h01) begin
        rx = {rx[6:0], mosi};
        if (bit_count == 15) sequential = rx == 8'h40;
      end else if (bit_count < 32) begin
        addr = {addr[22:0], mosi};
        if (bit_count == 31 && cmd == 8'h03) tx = mem[addr[16:0]];
      end else begin
        rx = {rx[6:0], mosi};
        if ((bit_count - 32) % 8 == 7) begin
          if (cmd == 8'h02) mem[addr[16:0]] = rx;
          if (sequential) addr = addr + 1'b1;
          if (cmd == 8'h03) tx = mem[addr[16:0]];
        end
      end
      bit_count = bit_count + 1;
    end
  always @(negedge sck)
    if (!cs_n && cmd == 8'h03) begin
      if (quad && bit_count >= 10)
        qin = bit_count % 2 == 0 ? mem[addr[16:0]][7:4] : mem[addr[16:0]][3:0];
      else if (!quad && bit_count >= 32) begin
        miso = tx[7];
        tx   = {tx[6:0], 1'b0};
      end
    end
endmodule
