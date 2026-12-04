`timescale 1ns/1ps
// Self-checking random testbench for sparse_dot_top.
// plusargs: +seed=<int> +n=<vectors> +novcd
module tb;
    reg                clk = 0, rst_n = 0;
    reg                in_valid = 0, in_last = 0;
    reg  signed [7:0]  score = 0, thr = 0, a = 0, b = 0;
    wire               out_valid;
    wire signed [23:0] out_sum;
    wire [6:0]         out_nnz;

    sparse_dot_top dut (
        .clk(clk), .rst_n(rst_n), .in_valid(in_valid), .in_last(in_last),
        .score(score), .thr(thr), .a(a), .b(b),
        .out_valid(out_valid), .out_sum(out_sum), .out_nnz(out_nnz));

    always #5 clk = ~clk;

    // expected results, in order
    reg signed [23:0] q_sum [0:65535];
    reg [6:0]         q_nnz [0:65535];
    integer q_head = 0, q_tail = 0;
    integer seed, n, v, k, len, errors = 0, checks = 0, m_acc = 0, m_nnz = 0, idle;

    always @(posedge clk) if (rst_n) begin
        if (in_valid) begin
            if (score >= thr) begin
                m_acc = m_acc + a * b;
                m_nnz = m_nnz + 1;
            end
            if (in_last) begin
                q_sum[q_tail] = m_acc[23:0];
                q_nnz[q_tail] = m_nnz[6:0];
                q_tail = q_tail + 1;
                m_acc = 0; m_nnz = 0;
            end
        end
        if (out_valid) begin
            checks = checks + 1;
            if (q_head == q_tail) begin
                errors = errors + 1;
                if (errors <= 8) $display("[FAIL] t=%0t unexpected out_valid (no vector pending)", $time);
            end else begin
                if (out_sum !== q_sum[q_head]) begin
                    errors = errors + 1;
                    if (errors <= 8)
                        $display("[FAIL] t=%0t vector #%0d out_sum: got %0d, expected %0d",
                                 $time, q_head, out_sum, q_sum[q_head]);
                end
                if (out_nnz !== q_nnz[q_head]) begin
                    errors = errors + 1;
                    if (errors <= 8)
                        $display("[FAIL] t=%0t vector #%0d out_nnz: got %0d, expected %0d",
                                 $time, q_head, out_nnz, q_nnz[q_head]);
                end
                q_head = q_head + 1;
            end
        end
    end

    initial begin
        if (!$value$plusargs("seed=%d", seed)) seed = 1;
        if (!$value$plusargs("n=%d", n)) n = 50;
        if (!$test$plusargs("novcd")) begin
            $dumpfile("dump.vcd");
            $dumpvars(0, tb);
        end
        repeat (3) @(negedge clk);
        rst_n = 1;
        for (v = 0; v < n; v = v + 1) begin
            len = 2 + ({$random(seed)} % 14);
            @(negedge clk);
            thr = $random(seed) % 64;
            k = 0;
            while (k < len) begin
                in_valid = ({$random(seed)} % 100) < 75;
                // data pins toggle even on idle cycles, as on a real bus
                score = $random(seed);
                a     = $random(seed);
                b     = $random(seed);
                in_last = in_valid && (k == len - 1);
                if (in_valid) k = k + 1;
                @(negedge clk);
            end
            in_valid = 0; in_last = 0;
        end
        idle = 0;
        while (q_head < q_tail && idle < 20) begin
            @(negedge clk);
            idle = idle + 1;
        end
        if (q_head != q_tail) begin
            errors = errors + 1;
            $display("[FAIL] t=%0t %0d vector result(s) never produced", $time, q_tail - q_head);
        end
        if (errors == 0) $display("TEST PASSED (%0d vectors checked)", checks);
        else             $display("TEST FAILED (%0d errors, %0d vectors checked)", errors, checks);
        $finish;
    end
endmodule
