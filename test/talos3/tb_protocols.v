/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`timescale 1ns / 1ps

// Continuous post-fabrication reprogrammability proof across UART RX, UART TX, SPI, and I2C.
module tb_protocols;
  reg clk = 0;
  reg rst_n = 0;
  reg ena = 1;
  reg [7:0] ui_in = 8'h0C;  // host_cs_n=1, ui_in[3]=1 (UART RX idle high)
  wire [7:0] uo_out, uio_out, uio_oe;
  wire [7:0] uio_bus;
  wire [3:0] sram_qin;

  reg slave_scl_low = 0;
  reg slave_sda_low = 0;

  assign uio_bus[5:0] = {
      uio_oe[5] ? uio_out[5] : sram_qin[3],
      uio_oe[4] ? uio_out[4] : sram_qin[2],
      uio_oe[3] ? uio_out[3] : 1'b0,
      uio_oe[2] ? uio_out[2] : sram_qin[1],
      uio_oe[1] ? uio_out[1] : sram_qin[0],
      uio_oe[0] ? uio_out[0] : 1'b0
  };
  assign uio_bus[6] = (uio_oe[6] ? uio_out[6] : 1'b1) & ~slave_scl_low;
  assign uio_bus[7] = (uio_oe[7] ? uio_out[7] : 1'b1) & ~slave_sda_low;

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
  integer cycle_cnt = 0;
  always @(posedge clk) cycle_cnt <= cycle_cnt + 1;
  initial begin
    #80_000_000;
    $display("FAIL tb_protocols global timeout");
    $finish(1);
  end

  task spi_byte(input [7:0] tx, output [7:0] rx);
    integer b;
    begin
      rx = 8'd0;
      for (b = 7; b >= 0; b = b - 1) begin
        ui_in[1] = tx[b];
        repeat (8) @(posedge clk);
        ui_in[0] = 1'b1;
        repeat (8) @(posedge clk);
        rx[b] = uo_out[0];
        ui_in[0] = 1'b0;
      end
      repeat (6) @(posedge clk);
    end
  endtask

  task host_write(input [6:0] addr, input [7:0] val);
    reg [7:0] dummy;
    begin
      ui_in[2] = 1'b0;
      repeat (8) @(posedge clk);
      spi_byte({1'b0, addr}, dummy);
      spi_byte(val, dummy);
      ui_in[2] = 1'b1;
      repeat (10) @(posedge clk);
    end
  endtask

  task host_read(input [6:0] addr, output [7:0] val);
    reg [7:0] dummy;
    begin
      ui_in[2] = 1'b0;
      repeat (8) @(posedge clk);
      spi_byte({1'b1, addr}, dummy);
      spi_byte(8'h00, val);
      ui_in[2] = 1'b1;
      repeat (10) @(posedge clk);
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

  // Program all 256 neurons up to last_row, 64 xbar entries, and 16 io_cfg bytes via Host SPI.
  task program_via_host_spi(input [255*8+7:0] hex_path_unused);
    begin
    end
  endtask

  reg [7:0] image_buf [0:2639];
  task load_image_host_spi(input [7:0] last_row_val);
    integer nid, k;
    begin
      host_write(7'h00, 8'h40);  // clear_model (reset spikes + IO state without hard chip reset)
      host_write(7'h04, last_row_val);
      // Program only active rows [0..last_row_val] across all 4 banks via Host SPI
      for (k = 0; k < 4; k = k + 1) begin
        for (nid = 64 * k; nid <= 64 * k + last_row_val; nid = nid + 1) begin
          host_write(7'h14, image_buf[8*nid+0]);
          host_write(7'h15, image_buf[8*nid+1]);
          host_write(7'h16, image_buf[8*nid+2]);
          host_write(7'h17, image_buf[8*nid+3]);
          host_write(7'h18, image_buf[8*nid+4]);
          host_write(7'h19, image_buf[8*nid+5]);
          host_write(7'h1a, image_buf[8*nid+6]);
          host_write(7'h1b, image_buf[8*nid+7]);
          host_write(7'h1c, image_buf[2048+2*nid+0]);
          host_write(7'h1d, image_buf[2048+2*nid+1]);
          host_write(7'h1e, nid[7:0]);
          host_write(7'h00, 8'h10);  // direct_commit
          wait_not_busy;
        end
      end
      host_write(7'h0d, 8'd0);
      for (k = 0; k < 64; k = k + 1) host_write(7'h0e, image_buf[2560+k]);
      for (k = 0; k < 16; k = k + 1) host_write(7'h20 + k[6:0], image_buf[2624+k]);
      host_write(7'h00, 8'h20);  // io_reset syncs pin_init
    end
  endtask

  task load_image_sqi(input [7:0] last_row_val);
    integer i;
    begin
      host_write(7'h00, 8'h40);
      host_write(7'h04, last_row_val);
      for (i = 0; i < 2640; i = i + 1) sram.mem[i] = image_buf[i];
      host_write(7'h10, 8'h00);
      host_write(7'h11, 8'h00);
      host_write(7'h12, 8'h00);
      host_write(7'h00, 8'h01);  // load via SQI
      wait_not_busy;
    end
  endtask

  // Independent UART transmitter BFM -> drives ui_in[3]
  task uart_bfm_send(input integer bit_clks, input [7:0] data, input stop_bit);
    integer b;
    begin
      ui_in[3] = 1'b0;  // Start
      repeat (bit_clks) @(posedge clk);
      for (b = 0; b < 8; b = b + 1) begin
        ui_in[3] = data[b];
        repeat (bit_clks) @(posedge clk);
      end
      ui_in[3] = stop_bit;
      repeat (bit_clks) @(posedge clk);
      ui_in[3] = 1'b1;
      repeat (40) @(posedge clk);
    end
  endtask

  // Independent UART receiver monitor <- watches uo_out[3] and verifies exact zero-jitter timing
  task uart_bfm_expect_tx(input integer bit_clks, input [7:0] expected);
    reg [7:0] rx;
    integer b, start_t, bit_t;
    begin
      rx = 8'd0;
      @(negedge uo_out[3]);
      @(negedge clk);
      start_t = cycle_cnt - 1;
      repeat (bit_clks / 2) @(negedge clk);
      if (uo_out[3] !== 1'b0) begin
        $display("FAIL UART TX false start bit");
        $finish(1);
      end
      for (b = 0; b < 8; b = b + 1) begin
        repeat (bit_clks) @(negedge clk);
        rx[b] = uo_out[3];
        bit_t = cycle_cnt - start_t;
        if (bit_t !== (1 + bit_clks / 2 + (b + 1) * bit_clks)) begin
          $display("FAIL UART TX bit %0d timing drift: delta=%0d", b, bit_t);
          $finish(1);
        end
      end
      repeat (bit_clks) @(negedge clk);
      if (uo_out[3] !== 1'b1) begin
        $display("FAIL UART TX bad stop bit");
        $finish(1);
      end
      if (rx !== expected) begin
        $display("FAIL UART TX byte mismatch: got %h expected %h", rx, expected);
        $finish(1);
      end
    end
  endtask

  // Independent SPI Mode-0 slave BFM: CS_n=uo[3], SCK=uo[4], MOSI=uo[5], MISO=ui[3]
  task spi_slave_bfm(input [7:0] miso_byte, output [7:0] mosi_byte);
    integer b;
    begin
      mosi_byte = 8'd0;
      @(negedge uo_out[3]);
      ui_in[3] = miso_byte[7];
      for (b = 7; b >= 0; b = b - 1) begin
        @(posedge uo_out[4]);
        mosi_byte[b] = uo_out[5];
        if (b > 0) begin
          @(negedge uo_out[4]);
          ui_in[3] = miso_byte[b-1];
        end
      end
      @(posedge uo_out[3]);
      ui_in[3] = 1'b1;
    end
  endtask

  // Independent I2C target BFM on open-drain uio_bus[6]=SCL, uio_bus[7]=SDA
  task i2c_target_bfm(
      input ack_addr,
      input ack_data,
      output integer starts,
      output integer stops,
      output [7:0] rx0,
      output [7:0] rx1,
      output integer byte_cnt
  );
    reg active, done_stop;
    reg [7:0] sh;
    integer bit_i;
    begin
      starts = 0;
      stops = 0;
      byte_cnt = 0;
      rx0 = 0;
      rx1 = 0;
      slave_scl_low = 0;
      slave_sda_low = 0;
      done_stop = 0;

      // Wait for START (SDA falls while SCL == 1)
      @(negedge uio_bus[7]);
      if (uio_bus[6] !== 1'b1) begin
        $display("FAIL I2C expected SCL==1 at START");
        $finish(1);
      end
      starts = starts + 1;

      while (!done_stop) begin
        bit_i = 0;
        sh = 8'd0;
        while (bit_i < 8 && !done_stop) begin
          @(posedge uio_bus[6]);
          if (uio_bus[6] === 1'b1 && uio_bus[7] === 1'b1 && bit_i == 0) begin
            // Might be STOP if SDA just rose while SCL == 1
          end
          if (uio_bus[6] === 1'b1) begin
            // Check STOP: wait for either SCL fall or SDA rise while SCL high
            sh = {sh[6:0], uio_bus[7]};
            bit_i = bit_i + 1;
            fork : watch_scl_or_stop
              begin
                @(negedge uio_bus[6]);
                disable watch_scl_or_stop;
              end
              begin
                @(posedge uio_bus[7]);
                if (uio_bus[6] === 1'b1) begin
                  stops = stops + 1;
                  done_stop = 1;
                end
                disable watch_scl_or_stop;
              end
            join
          end
        end

        if (!done_stop) begin
          if (byte_cnt == 0) rx0 = sh;
          else rx1 = sh;
          byte_cnt = byte_cnt + 1;

          // 9th clock ACK/NACK phase (drive ACK while SCL==0 until SCL rises & falls)
          if ((byte_cnt == 1 && ack_addr) || (byte_cnt == 2 && ack_data))
            slave_sda_low = 1'b1;
          else
            slave_sda_low = 1'b0;

          @(posedge uio_bus[6]);
          @(negedge uio_bus[6]);
          slave_sda_low = 1'b0;
          // If NACK was sent, expect STOP condition next!
          if ((byte_cnt == 1 && !ack_addr) || (byte_cnt == 2 && !ack_data) || (byte_cnt == 2)) begin
            // Wait for STOP: SCL goes 1, then SDA goes 1
            @(posedge uio_bus[6]);
            @(posedge uio_bus[7]);
            if (uio_bus[6] === 1'b1) begin
              stops = stops + 1;
              done_stop = 1;
            end
          end
        end
      end
    end
  endtask

  reg [7:0] r8, io_st, mosi_cap;
  integer s_cnt, p_cnt, b_cnt;
  reg [7:0] i2c_b0, i2c_b1;

  initial begin
    ena = 1'b1;
    rst_n = 1'b0;
    repeat (10) @(posedge clk);
    rst_n = 1'b1;
    repeat (150) @(posedge clk);

    // =========================================================================
    // PHASE 1: Program UART RX over Host SPI (no hard reset afterward)
    // =========================================================================
    $readmemh(`UART_RX_HEX, image_buf);
    load_image_host_spi(8'd31);

    // Inject short 6-clock noise glitch on UART RX: must be rejected!
    ui_in[3] = 1'b0;
    repeat (6) @(posedge clk);
    ui_in[3] = 1'b1;
    repeat (150) @(posedge clk);
    host_read(7'h05, io_st);
    if (io_st[2] !== 1'b0 || io_st[4] !== 1'b0 || io_st[5] !== 1'b0) begin
      $display("FAIL UART RX glitch triggered state: io_status=%h", io_st);
      $finish(1);
    end

    // Receive valid UART frames 0xA5 & 0x3C
    uart_bfm_send(100, 8'hA5, 1'b1);
    repeat (80) @(posedge clk);
    host_read(7'h05, io_st);
    host_read(7'h06, r8);
    if (!io_st[2] || !io_st[4] || io_st[5] || r8 !== 8'hA5) begin
      $display("FAIL UART RX 0xA5: status=%h rx=%h", io_st, r8); 
      $finish(1);
    end

    uart_bfm_send(100, 8'h3C, 1'b1);
    repeat (80) @(posedge clk);
    host_read(7'h06, r8);
    if (r8 !== 8'h3C) begin
      $display("FAIL UART RX 0x3C: rx=%h", r8);
      $finish(1);
    end

    // Framing error (stop=0): proto_err must assert!
    uart_bfm_send(100, 8'h55, 1'b0);
    repeat (80) @(posedge clk);
    host_read(7'h05, io_st);
    if (!io_st[5]) begin
      $display("FAIL UART RX missing framing error: status=%h", io_st);
      $finish(1);
    end
    $display("PASS Phase 1: UART RX (glitch reject + 0xA5 + 0x3C + framing error)");

    // =========================================================================
    // PHASE 2: Reprogram SAME silicon to UART TX via Host SPI
    // =========================================================================
    $readmemh(`UART_TX_HEX, image_buf);
    load_image_host_spi(8'd31);

    host_write(7'h07, 8'h5A);
    fork
      host_write(7'h00, 8'h08);  // proto_start
      uart_bfm_expect_tx(100, 8'h5A);
    join
    repeat (80) @(posedge clk);
    host_read(7'h05, io_st);
    if (!io_st[4] || io_st[5]) begin
      $display("FAIL UART TX 0x5A status=%h", io_st);
      $finish(1);
    end

    host_write(7'h07, 8'hC3);
    fork
      host_write(7'h00, 8'h08);
      uart_bfm_expect_tx(100, 8'hC3);
    join
    repeat (80) @(posedge clk);
    $display("PASS Phase 2: Reprogrammed to UART TX (0x5A + 0xC3 zero-jitter verified)");

    // =========================================================================
    // PHASE 3: Reprogram SAME silicon to SPI Mode-0 Controller via Host SPI
    // =========================================================================
    $readmemh(`SPI_HEX, image_buf);
    load_image_host_spi(8'd31);

    host_write(7'h07, 8'hD3);
    fork
      host_write(7'h00, 8'h08);
      spi_slave_bfm(8'h3C, mosi_cap);
    join
    repeat (100) @(posedge clk);
    host_read(7'h05, io_st);
    host_read(7'h06, r8);
    if (!io_st[2] || !io_st[4] || mosi_cap !== 8'hD3 || r8 !== 8'h3C) begin
      $display("FAIL SPI #1: status=%h mosi=%h miso_rx=%h", io_st, mosi_cap, r8);
      $finish(1);
    end

    host_write(7'h07, 8'h5E);
    fork
      host_write(7'h00, 8'h08);
      spi_slave_bfm(8'h91, mosi_cap);
    join
    repeat (100) @(posedge clk);
    host_read(7'h06, r8);
    if (mosi_cap !== 8'h5E || r8 !== 8'h91) begin
      $display("FAIL SPI #2: mosi=%h miso_rx=%h", mosi_cap, r8);
      $finish(1);
    end
    $display("PASS Phase 3: Reprogrammed to SPI Mode-0 Master (0xD3/0x3C & 0x5E/0x91)");

    // =========================================================================
    // PHASE 4: Reprogram SAME silicon to Open-Drain I2C Controller via SQI SRAM
    // =========================================================================
    $readmemh(`I2C_HEX, image_buf);
    load_image_sqi(8'd31);

    // Transaction 1: START + 0xA0(ACK) + 0x57(ACK) + STOP
    host_write(7'h07, 8'hA0);
    host_write(7'h0f, 8'h57);
    fork
      host_write(7'h00, 8'h08);
      i2c_target_bfm(1'b1, 1'b1, s_cnt, p_cnt, i2c_b0, i2c_b1, b_cnt);
    join
    repeat (150) @(posedge clk);
    host_read(7'h05, io_st);
    if (!io_st[4] || io_st[5] || s_cnt !== 1 || p_cnt !== 1 || b_cnt !== 2 ||
        i2c_b0 !== 8'hA0 || i2c_b1 !== 8'h57) begin
      $display("FAIL I2C #1 ACK: st=%h s=%0d p=%0d b=%0d %h %h",
               io_st, s_cnt, p_cnt, b_cnt, i2c_b0, i2c_b1);
      $finish(1);
    end

    // Transaction 2: Target NACKs address 0xB2 -> controller sets proto_err and issues clean STOP
    host_write(7'h07, 8'hB2);
    host_write(7'h0f, 8'h99);
    fork
      host_write(7'h00, 8'h08);
      i2c_target_bfm(1'b0, 1'b0, s_cnt, p_cnt, i2c_b0, i2c_b1, b_cnt);
    join
    repeat (150) @(posedge clk);
    host_read(7'h05, io_st);
    if (!io_st[4] || !io_st[5] || s_cnt !== 1 || p_cnt !== 1 || b_cnt !== 1 || i2c_b0 !== 8'hB2) begin
      $display("FAIL I2C #2 NACK: st=%h s=%0d p=%0d b=%0d %h",
               io_st, s_cnt, p_cnt, b_cnt, i2c_b0);
      $finish(1);
    end
    $display("PASS Phase 4: Reprogrammed via SQI to Open-Drain I2C Controller (ACK 2-byte + NACK abort)");

    $display("PASS ALL 4 REPROGRAMMABLE PROTOCOLS ON IDENTICAL RTL WITHOUT RESET!");
    $finish(0);
  end
endmodule
