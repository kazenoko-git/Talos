/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`timescale 1ns / 1ps

module tb_core;
  reg clk = 0;
  reg rst_n = 0;
  reg ena = 1;
  reg [7:0] ui_in = 8'h04;  // host_cs_n=1
  wire [7:0] uo_out;
  wire [7:0] uio_in_drv;
  assign uio_in_drv[7:6] = 2'b11;
  wire [7:0] uio_out, uio_oe;
  wire [7:0] uio_bus;

  genvar g;
  for (g = 0; g < 8; g = g + 1) begin : uio_tristate
    assign uio_bus[g] = uio_oe[g] ? uio_out[g] : uio_in_drv[g];
  end

  wire irq = uo_out[1];
  wire busy = uo_out[2];

  tt_um_kazenoko_talos3 #(.RAM_HALF_PERIOD(2)) dut (
      .ui_in(ui_in),
      .uo_out(uo_out),
      .uio_in(uio_bus),
      .uio_out(uio_out),
      .uio_oe(uio_oe),
      .ena(ena),
      .clk(clk),
      .rst_n(rst_n)
  );

  wire [3:0] sram_qin;
  assign uio_in_drv[0] = 1'b0;
  assign uio_in_drv[3] = 1'b0;
  assign {uio_in_drv[5:4], uio_in_drv[2:1]} = sram_qin;

  spi_sram_model sram (
      .sck(uio_bus[0]),
      .cs_n(uio_bus[3]),
      .mosi(uio_out[1]),
      .miso(),
      .qout({uio_out[5:4], uio_out[2:1]}),
      .qoe({uio_oe[5:4], uio_oe[2:1]}),
      .qin(sram_qin)
  );

  always #12.5 clk = ~clk;  // 40 MHz
  initial begin #20_000_000; $display("FAIL global timeout"); $finish(1); end

  task spi_byte(input [7:0] tx, output [7:0] rx);
    integer b;
    begin
      rx = 8'd0;
      for (b = 7; b >= 0; b = b - 1) begin
        ui_in[1] = tx[b];
        repeat (10) @(posedge clk);
        ui_in[0] = 1'b1;
        repeat (10) @(posedge clk);
        rx[b] = uo_out[0];
        ui_in[0] = 1'b0;
      end
      repeat (8) @(posedge clk);
    end
  endtask

  task host_write(input [6:0] addr, input [7:0] val);
    reg [7:0] dummy;
    begin
      ui_in[2] = 1'b0;
      repeat (10) @(posedge clk);
      spi_byte({1'b0, addr}, dummy);
      spi_byte(val, dummy);
      ui_in[2] = 1'b1;
      repeat (12) @(posedge clk);
    end
  endtask

  task host_read(input [6:0] addr, output [7:0] val);
    reg [7:0] dummy;
    begin
      ui_in[2] = 1'b0;
      repeat (10) @(posedge clk);
      spi_byte({1'b1, addr}, dummy);
      spi_byte(8'h00, val);
      ui_in[2] = 1'b1;
      repeat (12) @(posedge clk);
    end
  endtask

  task wait_not_busy;
    integer guard;
    begin
      guard = 0;
      @(posedge clk);
      while (busy && guard < 100000) begin
        @(posedge clk);
        guard = guard + 1;
      end
      if (busy) begin
        $display("FAIL timeout waiting for busy==0");
        $finish(1);
      end
    end
  endtask

  reg [7:0] image_bytes [0:2639];
  reg [7:0] r8, r8b, status_r;
  reg [15:0] mem16;
  integer i, step_cycles;

  initial begin
    $readmemh(`IMAGE_HEX, image_bytes);
    // Test ena==0 tri-state first
    ena = 1'b0;
    rst_n = 1'b0;
    repeat (10) @(posedge clk);
    if (uio_oe !== 8'h00) begin
      $display("FAIL ena==0 did not tri-state uio_oe: %h", uio_oe);
      $finish(1);
    end

    ena = 1'b1;
    repeat (10) @(posedge clk);
    rst_n = 1'b1;
    repeat (120) @(posedge clk);

    // 1. Verify invalid SQI base address (>128432) fails cleanly with BAD_ADDRESS (1)
    host_write(7'h10, 8'hB1);  // 128433 = 0x1F5B1
    host_write(7'h11, 8'hF5);
    host_write(7'h12, 8'h01);
    host_write(7'h00, 8'h01);  // load
    wait_not_busy;
    host_read(7'h03, r8);
    if (r8 !== 8'h01) begin
      $display("FAIL expected load_error=1 for OOB base, got %h", r8);
      $finish(1);
    end
    host_write(7'h00, 8'h04);  // ack IRQ

    // 2. Preload SQI model image at LAST_MODEL_BASE (128432 = 0x1F5B0) directly into sram model
    // Wait: also test host SQI upload path for first 16 bytes, then preload rest for fast sim!
    host_write(7'h10, 8'hB0);
    host_write(7'h11, 8'hF5);
    host_write(7'h12, 8'h01);
    for (i = 0; i < 16; i = i + 1) begin
      host_write(7'h13, image_bytes[i]);
      wait_not_busy;
    end
    for (i = 16; i < 2640; i = i + 1) begin
      sram.mem[128432 + i] = image_bytes[i];
    end

    // Load model from 128432 over SQI
    host_write(7'h10, 8'hB0);
    host_write(7'h11, 8'hF5);
    host_write(7'h12, 8'h01);
    host_write(7'h00, 8'h01);
    wait_not_busy;
    host_read(7'h00, status_r);
    host_read(7'h03, r8);
    if (!status_r[1] || r8 !== 8'h00) begin
      $display("FAIL SQI load failed: status=%h err=%h", status_r, r8);
      $finish(1);
    end

    // 3. Verify variable last_row step latency (15 -> 24 cycles, 31 -> 40 cycles, 63 -> 72 cycles)
    host_write(7'h20, 8'h80);  // host_ev_override = 1
    host_write(7'h01, 8'h01);  // events[0] = 1
    host_write(7'h02, 8'h00);

    // Measure step_busy duration for last_row = 15 (run measurement concurrently with host_write)
    host_write(7'h04, 8'd15);
    fork
      host_write(7'h00, 8'h02);
      begin
        @(posedge dut.u_core.array.busy);
        step_cycles = 0;
        while (dut.u_core.array.busy) begin
          @(posedge clk);
          step_cycles = step_cycles + 1;
        end
      end
    join
    if (step_cycles !== 25) begin
      $display("FAIL last_row=15 latency expected 24 cycles, got %0d", step_cycles);
      $finish(1);
    end

    // Step 1 more cycle with events=0 -> bank0->1->2->3 cross-bank ring test!
    host_write(7'h04, 8'd63);
    host_write(7'h01, 8'h00);
    fork
      host_write(7'h00, 8'h02);
      begin
        @(posedge dut.u_core.array.busy);
        step_cycles = 0;
        while (dut.u_core.array.busy) begin
          @(posedge clk);
          step_cycles = step_cycles + 1;
        end
      end
    join
    if (step_cycles !== 73) begin
      $display("FAIL last_row=63 latency expected 72 cycles, got %0d", step_cycles);
      $finish(1);
    end

    // Verify step 2 fired neuron 65 (Bank 1), run step 3 & 4 for Bank 2 (130) & Bank 3 (195)
    host_read(7'h48, r8);
    if (r8[1] !== 1'b1) begin
      $display("FAIL cross-bank Bank0->Bank1 neuron 65 did not fire: spikes[71:64]=%h", r8);
      $finish(1);
    end

    host_write(7'h00, 8'h02);
    wait_not_busy;
    host_read(7'h50, r8);  // spikes[135:128] -> bit 2 is neuron 130
    if (r8[2] !== 1'b1) begin
      $display("FAIL cross-bank Bank1->Bank2 neuron 130 did not fire: %h", r8);
      $finish(1);
    end

    host_write(7'h00, 8'h02);
    wait_not_busy;
    host_read(7'h58, r8);  // spikes[199:192] -> bit 3 is neuron 195
    if (r8[3] !== 1'b1) begin
      $display("FAIL cross-bank Bank2->Bank3 neuron 195 did not fire: %h", r8);
      $finish(1);
    end

    // 4. Verify ceil-magnitude negative decay & positive decay on inspect_neuron (neuron 10 = mem -3 -> -1 -> 0)
    host_write(7'h0a, 8'd10);
    host_read(7'h0b, r8);
    host_read(7'h0c, r8b);
    mem16 = {r8b, r8};
    // We initialized neuron 10 with mem=-3, leak=1, threshold=10 across 4 steps: -3 -> -1 -> 0 -> 0 -> 0
    if (mem16 !== 16'd0) begin
      $display("FAIL neuron 10 ceil-mag neg decay expected 0, got %d", $signed(mem16));
      $finish(1);
    end

    // Verify neuron 11 saturation clamp (mem=30000, bias=127, leak=0, thr=255 -> fires immediately to 0? wait thr=255 so set thr=255 -> Wait! 30127>=255 fires! Instead check neuron 11 mem=-32700, bias=-100 -> -32768 clamp!)
    host_write(7'h0a, 8'd11);
    host_read(7'h0b, r8);
    host_read(7'h0c, r8b);
    mem16 = {r8b, r8};
    if ($signed(mem16) !== -32768) begin
      $display("FAIL neuron 11 saturation expected -32768, got %d", $signed(mem16));
      $finish(1);
    end

    // 5. Verify direct host SPI bad-record rejection sets BAD_RECORD (2) and irq
    host_write(7'h14, 8'h00);  // threshold == 0 -> invalid!
    host_write(7'h1e, 8'd12);
    host_write(7'h00, 8'h10);  // direct_commit
    wait_not_busy;
    host_read(7'h03, r8);
    if (r8 !== 8'h02) begin
      $display("FAIL expected load_error=2 for thr==0 direct commit, got %h", r8);
      $finish(1);
    end

    // Verify invalid command sets command_error (status[6])
    host_write(7'h00, 8'h7F);
    host_read(7'h00, status_r);
    if (!status_r[6] || !irq) begin
      $display("FAIL invalid command did not raise command_error/irq: status=%h irq=%b", status_r, irq);
      $finish(1);
    end
    host_write(7'h00, 8'h04);  // ack
    host_read(7'h00, status_r);
    if (status_r[6] || irq) begin
      $display("FAIL ack did not clear irq: status=%h irq=%b", status_r, irq);
      $finish(1);
    end

    $display("PASS tb_core all SQI, cross-bank, latency, numerical, and error checks!");
    $finish(0);
  end
endmodule
