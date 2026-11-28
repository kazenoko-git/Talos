`timescale 1ns/1ps
module tb_fpga_system;
 reg clk,rst_n,host_sck,host_cs_n,host_mosi;
 wire [7:0] uo,uio_out,uio_oe;
 wire [3:0] qin;
 wire host_miso=uo[0],irq=uo[1],busy=uo[2];
 tt_um_kazenoko_talos2 u_submission(
 .ui_in({5'b0,host_cs_n,host_mosi,host_sck}),.uo_out(uo),
 .uio_in({2'b0,qin[3:2],1'b0,qin[1:0],1'b0}),
 .uio_out(uio_out),.uio_oe(uio_oe),.ena(1'b1),.clk(clk),.rst_n(rst_n));
 talos_fpga_sram u_memory(.clk(clk),.rst_n(rst_n),.sck(uio_out[0]),.cs_n(uio_out[3]),
 .qout({uio_out[5:4],uio_out[2:1]}),.qin(qin));
endmodule
