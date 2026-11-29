/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
// FPGA-only 2 KiB serial/SQI SRAM emulator. Not part of the fabricated ASIC.
// Addresses above 2047 alias: use only the 1152-byte shared image here.
`default_nettype none
module talos_fpga_sram (
    input wire clk,
    rst_n,
    sck,
    cs_n,
    input wire [3:0] qout,
    output reg [3:0] qin
);
  reg [7:0] mem[0:2047];
  reg [7:0] read_byte;
  reg old_sck, old_cs, quad, sequential;
  reg [7:0] rx, cmd;
  reg [23:0] addr;
  reg [ 5:0] count;
  reg [ 3:0] high_nibble;
  always @(posedge clk) begin
    read_byte <= mem[addr[10:0]];
    old_sck <= sck;
    old_cs <= cs_n;
    if (!rst_n) begin
      old_sck <= 0;
      old_cs <= 1;
      quad <= 0;
      sequential <= 0;
      rx <= 0;
      cmd <= 0;
      addr <= 0;
      count <= 0;
      qin <= 0;
      high_nibble <= 0;
    end else begin
      if (old_cs && !cs_n) begin
        count <= 0;
        rx <= 0;
        cmd <= 0;
        addr <= 0;
      end
      if (!old_cs && cs_n) begin
        if (!quad && count == 8 && cmd == 8'h38) quad <= 1;
        else if (quad && count == 2 && cmd == 8'hff) quad <= 0;
      end
      if (!cs_n && !old_sck && sck) begin
        // Saturate the count after the header, retaining parity for burst bytes.
        count <= count == 63 ? 32 : count + 1'b1;
        if (quad) begin
          if (count < 2) begin
            rx <= {rx[3:0], qout};
            if (count == 1) cmd <= {rx[3:0], qout};
          end else if (count < 8) addr <= {addr[19:0], qout};
          else if (cmd == 8'h02) begin
            high_nibble <= qout;
            if (count[0]) begin
              mem[addr[10:0]] <= {high_nibble, qout};
              if (sequential) addr <= addr + 1'b1;
            end
          end else if (cmd == 8'h03 && count >= 10 && count[0] && sequential) addr <= addr + 1'b1;
        end else begin
          rx <= {rx[6:0], qout[0]};
          if (count == 7) cmd <= {rx[6:0], qout[0]};
          if (cmd == 8'h01 && count == 15) sequential <= {rx[6:0], qout[0]} == 8'h40;
        end
      end
      if (!cs_n && old_sck && !sck && quad && cmd == 8'h03 && count >= 10)
        qin <= count[0] ? read_byte[3:0] : read_byte[7:4];
    end
  end
endmodule
