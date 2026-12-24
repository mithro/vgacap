// SPDX-License-Identifier: Apache-2.0
// Icarus testbench for the generated vgacap_uo_sampler.v: reads +count
// lines from +in (hex, one per line: strobe in bit 8, uo in bits 7:0), and
// drives one per clock after a reset. On each clock edge it writes the
// outputs the edge sees, "data valid count", to +out: those of the previous
// input, as Migen's simulator reads them. Then it runs +tail clocks with
// strobe low.
`timescale 1ns/1ps
module tb;
    reg sys_clk = 0;
    reg sys_rst = 1;
    reg [7:0] uo = 0;
    reg strobe = 0;
    wire [7:0] data;
    wire valid;
    wire [31:0] count;

    vgacap_uo_sampler dut (
        .sys_clk(sys_clk), .sys_rst(sys_rst),
        .uo(uo), .strobe(strobe),
        .data(data), .valid(valid), .count(count)
    );

    always #5 sys_clk = ~sys_clk;

    reg [8:0] mem [0:65535];
    integer count_in, tail, i, fd;
    reg [8*256-1:0] in_path, out_path;

    task step;
        begin
            @(posedge sys_clk);
            $fwrite(fd, "%02x %0d %0d\n", data, valid, count);
        end
    endtask

    initial begin
        if (!$value$plusargs("in=%s", in_path) || !$value$plusargs("count=%d", count_in) ||
            !$value$plusargs("out=%s", out_path)) begin
            $display("usage: +in=FILE +count=N +out=FILE [+tail=N]");
            $finish;
        end
        if (!$value$plusargs("tail=%d", tail)) tail = 2;
        $readmemh(in_path, mem);
        fd = $fopen(out_path, "w");
        repeat (4) @(posedge sys_clk);
        #1 sys_rst = 0;
        for (i = 0; i < count_in; i = i + 1) begin
            uo <= mem[i][7:0];
            strobe <= mem[i][8];
            step;
        end
        strobe <= 0;
        for (i = 0; i < tail; i = i + 1) step;
        $fclose(fd);
        $finish;
    end
endmodule
