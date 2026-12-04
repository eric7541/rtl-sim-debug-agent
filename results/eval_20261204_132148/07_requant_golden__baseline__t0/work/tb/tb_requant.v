`timescale 1ns/1ps
// Bit-exact check of requant against golden vectors exported from the software model.
// Like most vector-replay benches it stops at the first mismatch.
// plusargs: +set=<0|1|2> (vector set), +novcd
module tb;
    localparam N = 2000;
    reg               clk = 0, rst_n = 0;
    reg               in_valid = 0;
    reg signed [15:0] x = 0;
    wire              out_valid;
    wire signed [7:0] y;

    requant dut (.clk(clk), .rst_n(rst_n), .in_valid(in_valid), .x(x), .out_valid(out_valid), .y(y));

    always #5 clk = ~clk;

    reg [15:0] in_mem  [0:N-1];
    reg [7:0]  exp_mem [0:N-1];
    integer    set, in_idx = 0, out_idx = 0, lfsr = 32'h1234_5678, idle;
    wire signed [7:0] exp_y = exp_mem[out_idx];   // expected value for the next output

    always @(posedge clk) if (rst_n && out_valid) begin
        if (y !== exp_y) begin
            $display("[FAIL] t=%0t sample %0d: got %0d, expected %0d", $time, out_idx, y, exp_y);
            $display("TEST FAILED (stopped at first mismatch; %0d samples matched before it)", out_idx);
            $finish;
        end
        out_idx = out_idx + 1;
    end

    initial begin
        if (!$value$plusargs("set=%d", set)) set = 0;
        case (set)
            1: begin $readmemh("tb/vectors/in_b.hex", in_mem); $readmemh("tb/vectors/exp_b.hex", exp_mem); end
            2: begin $readmemh("tb/vectors/in_c.hex", in_mem); $readmemh("tb/vectors/exp_c.hex", exp_mem); end
            default: begin $readmemh("tb/vectors/in.hex", in_mem); $readmemh("tb/vectors/exp.hex", exp_mem); end
        endcase
        if (!$test$plusargs("novcd")) begin
            $dumpfile("dump.vcd");
            $dumpvars(0, tb);
        end
        repeat (3) @(negedge clk);
        rst_n = 1;
        while (in_idx < N) begin
            @(negedge clk);
            lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
            in_valid = (lfsr[3:0] != 4'd0);          // occasional idle cycle
            if (in_valid) begin
                x = in_mem[in_idx];
                in_idx = in_idx + 1;
            end
        end
        @(negedge clk);
        in_valid = 0; idle = 0;
        while (out_idx < N && idle < 20) begin
            @(negedge clk);
            idle = idle + 1;
        end
        if (out_idx == N) $display("TEST PASSED (%0d samples bit-exact)", N);
        else              $display("TEST FAILED (only %0d of %0d outputs produced)", out_idx, N);
        $finish;
    end
endmodule
