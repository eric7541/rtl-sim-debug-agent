`timescale 1ns/1ps
// Self-checking random testbench for fxp_mac.
// plusargs: +seed=<int> +n=<vectors> +novcd
module tb;
    reg                clk = 0, rst_n = 0;
    reg                in_valid = 0, in_last = 0;
    reg  signed [7:0]  a = 0, b = 0;
    wire               out_valid;
    wire signed [23:0] out_sum;

    fxp_mac #(.AW(24)) dut (
        .clk(clk), .rst_n(rst_n), .in_valid(in_valid), .in_last(in_last),
        .a(a), .b(b), .out_valid(out_valid), .out_sum(out_sum));

    always #5 clk = ~clk;

    integer seed, n, v, k, len, errors = 0, checks = 0, m_acc = 0, vec = 0;
    reg                exp_valid = 0;
    reg signed [23:0]  exp_sum = 0;
    integer            exp_vec = 0;

    always @(posedge clk) if (rst_n) begin
        checks = checks + 1;
        if (out_valid !== exp_valid) begin
            errors = errors + 1;
            if (errors <= 8) $display("[FAIL] t=%0t out_valid: got %b, expected %b", $time, out_valid, exp_valid);
        end
        if (exp_valid && out_sum !== exp_sum) begin
            errors = errors + 1;
            if (errors <= 8)
                $display("[FAIL] t=%0t vector #%0d out_sum: got %0d, expected %0d", $time, exp_vec, out_sum, exp_sum);
        end
        exp_valid <= in_valid && in_last;
        if (in_valid) begin
            m_acc = m_acc + a * b;
            if (in_last) begin
                exp_sum <= m_acc[23:0];
                exp_vec <= vec;
                m_acc = 0;
                vec = vec + 1;
            end
        end
    end

    initial begin
        if (!$value$plusargs("seed=%d", seed)) seed = 1;
        if (!$value$plusargs("n=%d", n)) n = 60;
        if (!$test$plusargs("novcd")) begin
            $dumpfile("dump.vcd");
            $dumpvars(0, tb);
        end
        repeat (3) @(negedge clk);
        rst_n = 1;
        for (v = 0; v < n; v = v + 1) begin
            len = 1 + ({$random(seed)} % 12);
            k = 0;
            while (k < len) begin
                @(negedge clk);
                in_valid = ({$random(seed)} % 100) < 75;
                // vectors 0..2: non-negative operands only
                a = (v < 3) ? ({$random(seed)} % 128) : $random(seed);
                b = (v < 3) ? ({$random(seed)} % 128) : $random(seed);
                in_last = in_valid && (k == len - 1);
                if (in_valid) k = k + 1;
            end
        end
        @(negedge clk);
        in_valid = 0; in_last = 0;
        repeat (3) @(negedge clk);
        if (errors == 0) $display("TEST PASSED (%0d checks)", checks);
        else             $display("TEST FAILED (%0d errors in %0d checks)", errors, checks);
        $finish;
    end
endmodule
