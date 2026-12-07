/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none
module spiking_engine #(
    parameter integer NEURONS = 32,
    parameter integer FANIN = 8,
    parameter integer WAIT_LIMIT = 65535,
    CACHE_NEURONS = 0
) (
    input wire clk,
    rst_n,
    start,
    clear_state,
    abort,
    ack,
    invalidate_config,
    input wire [15:0] events,
    output wire busy,
    output reg state_valid,
    result_valid,
    output reg [3:0] error,
    output reg [15:0] sequence_id,
    output reg [NEURONS-1:0] spikes,
    output wire mem_valid,
    mem_write,
    mem_more,
    output wire [16:0] mem_addr,
    output wire [7:0] mem_wdata,
    input wire mem_ready,
    mem_done,
    mem_error,
    input wire [7:0] mem_rdata
);
  localparam integer PARAM_BASE = NEURONS * FANIN, STATE_BASE = PARAM_BASE + 8 * NEURONS;
  localparam [2:0] IDLE=0, REQUEST=1, WAIT_RESPONSE=2, UPDATE=3, LEAK=4, BASE=5, TOTAL=6, ACCUMULATE=7;
  localparam [2:0] PARAM = 0, VLO = 1, VHI = 2, EDGE = 3, WLO = 4, WHI = 5, CLEAR = 6;
  reg [2:0] state, phase;
  reg [5:0] neuron;
  reg [3:0] slot;
  reg [2:0] byte_idx;
  reg [7:0] clear_idx;
  reg [15:0] frame, threshold;
  reg signed [15:0] bias, old_membrane, write_membrane;
  reg [6:0] gain;
  reg [2:0] leak;
  reg [7:0] mapping, input_gain;
  reg bad_param;
  reg signed [17:0] current;
  reg signed [7:0] edge_delta;
  reg [NEURONS-1:0] next_spikes;
  reg [15:0] wait_count;
  wire fire;
  wire signed [15:0] updated;
  // Replace all old spike bits before publishing a completed step.
  always @(posedge clk) begin
    if (state == UPDATE && !abort)
      next_spikes <= (next_spikes >> 1) | ({{(NEURONS - 1) {1'b0}}, fire} << (NEURONS - 1));
  end
  // Rotate cached bytes so each scan starts at the same position.
  localparam integer CACHE_BITS = 8 * ((CACHE_NEURONS > 0) ? CACHE_NEURONS * (8 + FANIN) : 1);
  reg [CACHE_BITS-1:0] config_cache;
  reg cache_valid;
  wire config_byte = neuron < CACHE_NEURONS && (phase == PARAM || phase == EDGE);
  wire cache_hit = state == REQUEST && config_byte && cache_valid;
  wire [7:0] response_byte = cache_hit ? config_cache[CACHE_BITS-1-:8] : mem_rdata;
  generate
    if (CACHE_NEURONS > 0) begin : cache_storage
      always @(posedge clk) begin
        if (cache_hit || (state == WAIT_RESPONSE && mem_done && !mem_error && config_byte))
          config_cache <= {config_cache[CACHE_BITS-9:0], response_byte};
      end
    end else begin : no_cache
      always @(posedge clk) config_cache <= 0;
    end
  endgenerate
  wire [1:0] code = response_byte[7:6];
  wire [5:0] source = response_byte[5:0];
  assign busy = state != IDLE;
  assign mem_valid = state == REQUEST && !cache_hit;
  assign mem_write = phase == WLO || phase == WHI || phase == CLEAR;
  // Each continuation advances the SRAM byte address by one in the same direction.
  assign mem_more=(phase==PARAM && byte_idx!=7) || phase==VLO ||
                 (phase==EDGE && slot!=FANIN-1) || phase==WLO ||
                 (phase==CLEAR && clear_idx!=2*NEURONS-1);
  assign mem_wdata=phase==CLEAR ? 8'd0 : phase==WLO ? write_membrane[7:0] : write_membrane[15:8];
  assign mem_addr=phase==PARAM ? PARAM_BASE+neuron*8+byte_idx :
                 phase==EDGE ? neuron*FANIN+slot :
                 phase==CLEAR ? STATE_BASE+clear_idx :
                 STATE_BASE+neuron*2+((phase==VHI || phase==WHI)?1:0);
  lif_update u_lif (
      .clk(clk),
      .capture_leak(state == LEAK),
      .capture_base(state == BASE),
      .capture_total(state == TOTAL),
      .membrane(old_membrane),
      .base_membrane(old_membrane),
      .bias(bias),
      .recurrent_current(current),
      .threshold(threshold),
      .leak_shift(leak),
      .input_gain(input_gain),
      .input_code(mapping[5:4]),
      .input_event(frame[mapping[3:0]]),
      .fire(fire),
      .next_membrane(updated)
  );
  task fail;
    input [3:0] reason;
    begin
      cache_valid <= 0;
      state <= IDLE;
      error <= reason;
      state_valid <= 0;
      result_valid <= 0;
    end
  endtask
  task consume_byte;
    begin
      state <= REQUEST;
      case (phase)
        CLEAR: begin
          if (clear_idx == 2 * NEURONS - 1) begin
            state <= IDLE;
            state_valid <= 1;
            spikes <= 0;
            sequence_id <= 0;
          end else clear_idx <= clear_idx + 1'b1;
        end
        PARAM: begin
          case (byte_idx)
            0: threshold[7:0] <= response_byte;
            1: threshold[15:8] <= response_byte;
            2: bias[7:0] <= response_byte;
            3: bias[15:8] <= response_byte;
            4: begin
              gain <= response_byte[6:0];
              if (response_byte[7]) bad_param <= 1;
            end
            5: begin
              leak <= response_byte[2:0];
              if (response_byte[7:3] != 0) bad_param <= 1;
            end
            6: begin
              mapping <= response_byte;
              if (response_byte[7:6] != 0 || response_byte[5:4] == 3) bad_param <= 1;
            end
            7: input_gain <= response_byte;
          endcase
          if (byte_idx == 7) phase <= VLO;
          else byte_idx <= byte_idx + 1'b1;
        end
        VLO: begin
          old_membrane[7:0] <= response_byte;
          phase <= VHI;
        end
        VHI: begin
          old_membrane[15:8] <= response_byte;
          slot <= 0;
          current <= 0;
          phase <= EDGE;
          if (bad_param || threshold == 0 || threshold[15]) fail(4'd2);
        end
        EDGE: begin
          if (code == 3 || source >= NEURONS) fail(4'd2);
          else begin
            // Register the selected synapse contribution before the wide add.
            if (!spikes[source] || code == 0) edge_delta <= 0;
            else if (code == 1) edge_delta <= $signed({1'b0, gain});
            else edge_delta <= -$signed({1'b0, gain});
            state <= ACCUMULATE;
          end
        end
        WLO: phase <= WHI;
        WHI: begin
          if (neuron == NEURONS - 1) begin
            cache_valid <= CACHE_NEURONS > 0;
            state <= IDLE;
            spikes <= next_spikes;
            sequence_id <= sequence_id + 1'b1;
            result_valid <= 1;
          end else begin
            neuron <= neuron + 1'b1;
            byte_idx <= 0;
            bad_param <= 0;
            phase <= PARAM;
          end
        end
        default: fail(4'd2);
      endcase
    end
  endtask
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      cache_valid <= 0;
      state <= IDLE;
      phase <= PARAM;
      state_valid <= 0;
      result_valid <= 0;
      error <= 0;
      sequence_id <= 0;
      spikes <= 0;
      neuron <= 0;
      slot <= 0;
      byte_idx <= 0;
      clear_idx <= 0;
      frame <= 0;
      threshold <= 0;
      bias <= 0;
      old_membrane <= 0;
      write_membrane <= 0;
      gain <= 0;
      leak <= 0;
      mapping <= 0;
      input_gain <= 0;
      bad_param <= 0;
      current <= 0;
      edge_delta <= 0;
      wait_count <= 0;
    end else if (abort && busy) fail(4'd3);
    else begin
      if (invalidate_config) cache_valid <= 0;
      if (ack) begin
        result_valid <= 0;
        error <= 0;
      end
      case (state)
        IDLE: begin
          wait_count <= 0;
          if (clear_state) begin
            result_valid <= 0;
            state_valid <= 0;
            error <= 0;
            clear_idx <= 0;
            phase <= CLEAR;
            state <= REQUEST;
          end else if (start && !result_valid) begin
            if (!state_valid) error <= 4'd1;
            else begin
              error <= 0;
              neuron <= 0;
              byte_idx <= 0;
              bad_param <= 0;
              frame <= events;
              phase <= PARAM;
              state <= REQUEST;
            end
          end
        end
        REQUEST: begin
          if (cache_hit) consume_byte();
          else if (mem_ready) begin
            state <= WAIT_RESPONSE;
            wait_count <= 0;
          end else if (wait_count == WAIT_LIMIT) fail(4'd4);
          else wait_count <= wait_count + 1'b1;
        end
        WAIT_RESPONSE: begin
          if (mem_done) begin
            wait_count <= 0;
            if (mem_error) fail(4'd4);
            else consume_byte();
          end else if (wait_count == WAIT_LIMIT) fail(4'd4);
          else wait_count <= wait_count + 1'b1;
        end
        ACCUMULATE: begin
          current <= current + edge_delta;
          if (slot == FANIN - 1) state <= LEAK;
          else begin
            slot  <= slot + 1'b1;
            state <= REQUEST;
          end
        end
        LEAK: state <= BASE;
        BASE: state <= TOTAL;
        TOTAL: state <= UPDATE;
        UPDATE: begin
          write_membrane <= updated;
          phase <= WLO;
          state <= REQUEST;
        end
        default: fail(4'd2);
      endcase
    end
  end
endmodule
