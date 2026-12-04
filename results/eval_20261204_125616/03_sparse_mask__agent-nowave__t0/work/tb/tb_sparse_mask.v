`timescale 1ns/1ps
// Self-checking random testbench for sparse_mask.
// plusargs: +seed=<int> +n=<rows> +novcd
module tb;
    reg               clk = 0, rst_n = 0;
    reg               in_valid = 0, in_last = 0;
    reg  signed [7:0] in_score = 0, threshold = 0;
    wire              out_valid, out_keep, row_done;
    wire signed [7:0] out_score;
    wire [5:0]        out_idx;
    wire [6:0]        row_nnz;

    sparse_mask #(.W(8), .IW(6)) dut (
        .clk(clk), .rst_n(rst_n),
        .in_valid(in_valid), .in_last(in_last), .in_score(in_score), .threshold(threshold),
        .out_valid(out_valid), .out_keep(out_keep), .out_score(out_score), .out_idx(out_idx),
        .row_done(row_done), .row_nnz(row_nnz));

    always #5 clk = ~clk;

    integer seed, n, r, k, len, errors = 0, checks = 0;
    integer m_idx = 0, m_nnz = 0, m_keep;
    reg              exp_valid = 0, exp_keep = 0, exp_done = 0;
    reg signed [7:0] exp_score = 0;
    reg [5:0]        exp_idx = 0;
    reg [6:0]        exp_nnz = 0;
    reg signed [7:0] threshold_q = 0;

    always @(posedge clk) if (rst_n) begin
        // outputs seen now correspond to the inputs of the previous cycle
        checks = checks + 1;
        if (out_valid !== exp_valid) begin
            errors = errors + 1;
            if (errors <= 8) $display("[FAIL] t=%0t out_valid: got %b, expected %b", $time, out_valid, exp_valid);
        end
        if (exp_valid) begin
            if (out_keep !== exp_keep) begin
                errors = errors + 1;
                if (errors <= 8)
                    $display("[FAIL] t=%0t out_keep: got %b, expected %b (idx=%0d score=%0d threshold=%0d)",
                             $time, out_keep, exp_keep, exp_idx, exp_score, threshold_q);
            end
            if (out_score !== exp_score || out_idx !== exp_idx) begin
                errors = errors + 1;
                if (errors <= 8)
                    $display("[FAIL] t=%0t element: got score=%0d idx=%0d, expected score=%0d idx=%0d",
                             $time, out_score, out_idx, exp_score, exp_idx);
            end
        end
        if (row_done !== exp_done) begin
            errors = errors + 1;
            if (errors <= 8) $display("[FAIL] t=%0t row_done: got %b, expected %b", $time, row_done, exp_done);
        end
        if (exp_done && row_nnz !== exp_nnz) begin
            errors = errors + 1;
            if (errors <= 8) $display("[FAIL] t=%0t row_nnz: got %0d, expected %0d", $time, row_nnz, exp_nnz);
        end
        // reference model for the next cycle
        exp_valid <= in_valid;
        exp_done  <= in_valid && in_last;
        threshold_q <= threshold;
        if (in_valid) begin
            m_keep = (in_score >= threshold) ? 1 : 0;
            exp_keep  <= m_keep[0];
            exp_score <= in_score;
            exp_idx   <= m_idx[5:0];
            if (in_last) begin
                exp_nnz <= m_nnz + m_keep;
                m_nnz = 0;
                m_idx = 0;
            end else begin
                m_nnz = m_nnz + m_keep;
                m_idx = m_idx + 1;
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
        for (r = 0; r < n; r = r + 1) begin
            len = 4 + ({$random(seed)} % 13);
            @(negedge clk);
            // rows 0..3 use non-negative scores and thresholds only (typical post-ReLU data)
            threshold = (r < 4) ? ({$random(seed)} % 64) : (($random(seed) % 48));
            k = 0;
            while (k < len) begin
                in_valid = ({$random(seed)} % 100) < 80;
                in_score = (r < 4) ? ({$random(seed)} % 100) : $random(seed);
                in_last  = in_valid && (k == len - 1);
                if (in_valid) k = k + 1;
                @(negedge clk);
            end
            in_valid = 0; in_last = 0;
        end
        repeat (3) @(negedge clk);
        if (errors == 0) $display("TEST PASSED (%0d checks)", checks);
        else             $display("TEST FAILED (%0d errors in %0d checks)", errors, checks);
        $finish;
    end
endmodule
