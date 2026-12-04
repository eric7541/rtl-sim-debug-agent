`timescale 1ns/1ps
// Self-checking random testbench for sync_fifo (reference queue model).
// plusargs: +seed=<int> +n=<cycles> +novcd
module tb;
    reg        clk = 0, rst_n = 0;
    reg        wr_en = 0, rd_en = 0;
    reg  [7:0] wr_data = 0;
    wire       full, empty, rd_valid;
    wire [7:0] rd_data;

    sync_fifo #(.WIDTH(8), .DEPTH(8), .AW(3)) dut (
        .clk(clk), .rst_n(rst_n),
        .wr_en(wr_en), .wr_data(wr_data), .full(full),
        .rd_en(rd_en), .rd_data(rd_data), .rd_valid(rd_valid), .empty(empty));

    always #5 clk = ~clk;

    reg [7:0] q [0:65535];
    integer   q_head = 0, q_tail = 0, occ;
    integer   seed, n, i, errors = 0, checks = 0, phase, pw, pr;
    reg       exp_valid = 0;
    reg [7:0] exp_data  = 0;

    task fail(input [8*64-1:0] what, input integer got, input integer exp);
        begin
            errors = errors + 1;
            if (errors <= 8)
                $display("[FAIL] t=%0t %0s: got %0d, expected %0d (model occupancy=%0d)",
                         $time, what, got, exp, q_tail - q_head);
        end
    endtask

    always @(posedge clk) if (rst_n) begin
        occ = q_tail - q_head;
        checks = checks + 1;
        if (full  !== (occ == 8)) fail("full flag",  full,  (occ == 8));
        if (empty !== (occ == 0)) fail("empty flag", empty, (occ == 0));
        if (rd_valid !== exp_valid) fail("rd_valid", rd_valid, exp_valid);
        if (exp_valid && rd_data !== exp_data) fail("rd_data", rd_data, exp_data);
        // model: a read is honoured when not empty, a write when not full
        if (rd_en && occ > 0) begin
            exp_data  <= q[q_head];
            exp_valid <= 1'b1;
            q_head = q_head + 1;
        end else
            exp_valid <= 1'b0;
        if (wr_en && occ < 8) begin
            q[q_tail] = wr_data;
            q_tail = q_tail + 1;
        end
    end

    initial begin
        if (!$value$plusargs("seed=%d", seed)) seed = 1;
        if (!$value$plusargs("n=%d", n)) n = 400;
        if (!$test$plusargs("novcd")) begin
            $dumpfile("dump.vcd");
            $dumpvars(0, tb);
        end
        repeat (3) @(negedge clk);
        rst_n = 1;
        for (i = 0; i < n; i = i + 1) begin
            @(negedge clk);
            phase = (i / 40) % 4;
            case (phase)
                0: begin pw = 80; pr = 30; end
                1: begin pw = 30; pr = 80; end
                2: begin pw = 90; pr = 90; end
                default: begin pw = 50; pr = 50; end
            endcase
            wr_en   = ({$random(seed)} % 100) < pw;
            rd_en   = ({$random(seed)} % 100) < pr;
            wr_data = $random(seed);
        end
        @(negedge clk);
        wr_en = 0; rd_en = 0;
        repeat (3) @(negedge clk);
        if (errors == 0) $display("TEST PASSED (%0d checks)", checks);
        else             $display("TEST FAILED (%0d errors in %0d checks)", errors, checks);
        $finish;
    end
endmodule
