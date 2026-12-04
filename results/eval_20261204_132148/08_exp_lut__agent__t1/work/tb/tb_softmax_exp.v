`timescale 1ns/1ps
// Self-checking random testbench for softmax_exp (reference computed with real arithmetic).
// plusargs: +seed=<int> +n=<samples> +novcd
module tb;
    reg        clk = 0, rst_n = 0;
    reg        in_valid = 0;
    reg  [7:0] d = 0;
    wire       out_valid;
    wire [7:0] e;

    softmax_exp dut (.clk(clk), .rst_n(rst_n), .in_valid(in_valid), .d(d), .out_valid(out_valid), .e(e));

    always #5 clk = ~clk;

    integer seed, n, i, errors = 0, checks = 0, sample = 0;
    reg       exp_valid = 0;
    reg [7:0] exp_e = 0;
    integer   exp_sample = 0;

    always @(posedge clk) if (rst_n) begin
        if (out_valid !== exp_valid) begin
            errors = errors + 1;
            if (errors <= 8) $display("[FAIL] t=%0t out_valid: got %b, expected %b", $time, out_valid, exp_valid);
        end
        if (exp_valid) begin
            checks = checks + 1;
            if (e !== exp_e) begin
                errors = errors + 1;
                if (errors <= 8)
                    $display("[FAIL] t=%0t sample %0d: e got %0d, expected %0d", $time, exp_sample, e, exp_e);
            end
        end
        exp_valid <= in_valid;
        if (in_valid) begin
            exp_e      <= $rtoi(255.0 * $exp(-$itor(d) / 32.0) + 0.5);
            exp_sample <= sample;
            sample = sample + 1;
        end
    end

    initial begin
        if (!$value$plusargs("seed=%d", seed)) seed = 1;
        if (!$value$plusargs("n=%d", n)) n = 300;
        if (!$test$plusargs("novcd")) begin
            $dumpfile("dump.vcd");
            $dumpvars(0, tb);
        end
        repeat (3) @(negedge clk);
        rst_n = 1;
        for (i = 0; i < n; i = i + 1) begin
            @(negedge clk);
            in_valid = ({$random(seed)} % 100) < 85;
            d        = {$random(seed)} % 160;     // distances beyond ~5 time constants are clamped upstream
        end
        @(negedge clk);
        in_valid = 0;
        repeat (3) @(negedge clk);
        if (errors == 0) $display("TEST PASSED (%0d samples checked)", checks);
        else             $display("TEST FAILED (%0d errors in %0d samples)", errors, checks);
        $finish;
    end
endmodule
