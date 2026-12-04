`timescale 1ns/1ps
// Self-checking random testbench for skid_buffer (scoreboard on the output).
// plusargs: +seed=<int> +n=<items> +novcd
module tb;
    reg        clk = 0, rst_n = 0;
    reg        in_valid = 0, out_ready = 0;
    reg  [7:0] in_data = 0;
    wire       in_ready, out_valid;
    wire [7:0] out_data;

    skid_buffer #(.W(8)) dut (
        .clk(clk), .rst_n(rst_n),
        .in_valid(in_valid), .in_ready(in_ready), .in_data(in_data),
        .out_valid(out_valid), .out_ready(out_ready), .out_data(out_data));

    always #5 clk = ~clk;

    reg [7:0] q [0:65535];
    integer   q_head = 0, q_tail = 0;
    integer   seed, n, errors = 0, checks = 0, cycles = 0, phase, pin, pout, idle;
    reg       accepted = 1;   // last offered word was taken (or nothing offered)

    always @(posedge clk) if (rst_n) begin
        cycles = cycles + 1;
        // upstream handshake
        if (in_valid && in_ready) begin
            q[q_tail] = in_data;
            q_tail = q_tail + 1;
            accepted = 1;
        end else if (in_valid)
            accepted = 0;
        // downstream handshake
        if (out_valid && out_ready) begin
            checks = checks + 1;
            if (q_head == q_tail) begin
                errors = errors + 1;
                if (errors <= 8)
                    $display("[FAIL] t=%0t unexpected output word 0x%02h (nothing pending)", $time, out_data);
            end else begin
                if (out_data !== q[q_head]) begin
                    errors = errors + 1;
                    if (errors <= 8)
                        $display("[FAIL] t=%0t out_data: got 0x%02h, expected 0x%02h (output word #%0d)",
                                 $time, out_data, q[q_head], q_head);
                end
                q_head = q_head + 1;
            end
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
        while (q_tail < n && cycles < 20 * n + 200) begin
            @(negedge clk);
            phase = (cycles / 50) % 4;
            case (phase)
                0: begin pin = 90; pout = 40; end
                1: begin pin = 40; pout = 90; end
                2: begin pin = 95; pout = 95; end
                default: begin pin = 60; pout = 60; end
            endcase
            out_ready = ({$random(seed)} % 100) < pout;
            if (accepted) begin               // valid/ready rule: hold until accepted
                in_valid = ({$random(seed)} % 100) < pin;
                in_data  = $random(seed);
            end
        end
        // drain: downstream always ready, finish the word currently on offer, then stop sending
        out_ready = 1; idle = 0;
        @(negedge clk);
        while (!accepted && idle < 50) begin
            @(negedge clk);
            idle = idle + 1;
        end
        if (!accepted) begin
            errors = errors + 1;
            $display("[FAIL] t=%0t upstream word never accepted although downstream is ready (deadlock)", $time);
        end
        in_valid = 0; idle = 0;
        while (q_head < q_tail && idle < 50) begin
            @(negedge clk);
            idle = idle + 1;
        end
        if (q_head != q_tail) begin
            errors = errors + 1;
            $display("[FAIL] t=%0t %0d accepted word(s) never appeared at the output", $time, q_tail - q_head);
        end
        if (errors == 0) $display("TEST PASSED (%0d words checked)", checks);
        else             $display("TEST FAILED (%0d errors, %0d words checked)", errors, checks);
        $finish;
    end
endmodule
