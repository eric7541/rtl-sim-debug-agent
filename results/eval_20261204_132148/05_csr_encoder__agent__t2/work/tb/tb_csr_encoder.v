`timescale 1ns/1ps
// Self-checking random testbench for csr_encoder.
// plusargs: +seed=<int> +n=<matrices> +novcd
module tb;
    reg         clk = 0, rst_n = 0;
    reg         clear = 0, in_valid = 0, in_last = 0;
    reg  [7:0]  in_data = 0;
    wire        nz_valid, row_valid;
    wire [7:0]  nz_data;
    wire [5:0]  nz_col;
    wire [11:0] row_ptr;

    csr_encoder #(.DW(8), .CW(6), .PW(12)) dut (
        .clk(clk), .rst_n(rst_n), .clear(clear),
        .in_valid(in_valid), .in_last(in_last), .in_data(in_data),
        .nz_valid(nz_valid), .nz_data(nz_data), .nz_col(nz_col),
        .row_valid(row_valid), .row_ptr(row_ptr));

    always #5 clk = ~clk;

    integer seed, n, m, r, k, rows, len, errors = 0, checks = 0;
    integer m_col = 0, m_total = 0, m_row = 0;
    reg        exp_nz = 0, exp_row = 0;
    reg [7:0]  exp_data = 0;
    reg [5:0]  exp_col = 0;
    reg [11:0] exp_ptr = 0;
    integer    exp_rowid = 0;

    always @(posedge clk) if (rst_n) begin
        checks = checks + 1;
        if (nz_valid !== exp_nz) begin
            errors = errors + 1;
            if (errors <= 8) $display("[FAIL] t=%0t nz_valid: got %b, expected %b", $time, nz_valid, exp_nz);
        end
        if (exp_nz && (nz_data !== exp_data || nz_col !== exp_col)) begin
            errors = errors + 1;
            if (errors <= 8)
                $display("[FAIL] t=%0t non-zero: got (val=%0d,col=%0d), expected (val=%0d,col=%0d)",
                         $time, nz_data, nz_col, exp_data, exp_col);
        end
        if (row_valid !== exp_row) begin
            errors = errors + 1;
            if (errors <= 8) $display("[FAIL] t=%0t row_valid: got %b, expected %b", $time, row_valid, exp_row);
        end
        if (exp_row && row_ptr !== exp_ptr) begin
            errors = errors + 1;
            if (errors <= 8)
                $display("[FAIL] t=%0t row %0d row_ptr: got %0d, expected %0d", $time, exp_rowid, row_ptr, exp_ptr);
        end
        // reference model
        exp_nz  <= 1'b0;
        exp_row <= 1'b0;
        if (clear) begin
            m_col = 0; m_total = 0; m_row = 0;
        end else if (in_valid) begin
            if (in_data != 0) begin
                exp_nz   <= 1'b1;
                exp_data <= in_data;
                exp_col  <= m_col[5:0];
                m_total = m_total + 1;
            end
            if (in_last) begin
                exp_row   <= 1'b1;
                exp_ptr   <= m_total[11:0];
                exp_rowid <= m_row;
                m_row = m_row + 1;
                m_col = 0;
            end else
                m_col = m_col + 1;
        end
    end

    initial begin
        if (!$value$plusargs("seed=%d", seed)) seed = 1;
        if (!$value$plusargs("n=%d", n)) n = 12;
        if (!$test$plusargs("novcd")) begin
            $dumpfile("dump.vcd");
            $dumpvars(0, tb);
        end
        repeat (3) @(negedge clk);
        rst_n = 1;
        for (m = 0; m < n; m = m + 1) begin
            @(negedge clk);
            in_valid = 0; in_last = 0; clear = 1;
            @(negedge clk);
            clear = 0;
            rows = 3 + ({$random(seed)} % 6);
            for (r = 0; r < rows; r = r + 1) begin
                len = 4 + ({$random(seed)} % 13);
                k = 0;
                while (k < len) begin
                    in_valid = ({$random(seed)} % 100) < 80;
                    // ~35% density
                    in_data  = (({$random(seed)} % 100) < 35) ? (1 + ({$random(seed)} % 255)) : 8'd0;
                    in_last  = in_valid && (k == len - 1);
                    if (in_valid) k = k + 1;
                    @(negedge clk);
                end
                in_valid = 0; in_last = 0;
            end
        end
        repeat (3) @(negedge clk);
        if (errors == 0) $display("TEST PASSED (%0d checks)", checks);
        else             $display("TEST FAILED (%0d errors in %0d checks)", errors, checks);
        $finish;
    end
endmodule
