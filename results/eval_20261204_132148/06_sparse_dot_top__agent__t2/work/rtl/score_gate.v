// Threshold gate for attention scores.
// rev B: input register added for timing closure -> total latency is 2 cycles.
module score_gate (
    input                clk,
    input                rst_n,
    input                in_valid,
    input                in_last,
    input  signed [7:0]  score,
    input  signed [7:0]  thr,
    output reg           g_valid,
    output reg           g_last,
    output reg           g_keep
);
    reg              v1, l1;
    reg signed [7:0] s1, t1;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            v1 <= 1'b0; l1 <= 1'b0; s1 <= 0; t1 <= 0;
            g_valid <= 1'b0; g_last <= 1'b0; g_keep <= 1'b0;
        end else begin
            // stage 1: register inputs
            v1 <= in_valid;
            l1 <= in_last;
            s1 <= score;
            t1 <= thr;
            // stage 2: compare
            g_valid <= v1;
            g_last  <= l1;
            g_keep  <= (s1 >= t1);
        end
    end
endmodule
