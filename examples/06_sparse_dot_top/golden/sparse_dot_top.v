// Sparse dot product: sum over i of a[i]*b[i] for elements whose attention
// score passes the threshold. Also reports how many elements were kept.
module sparse_dot_top (
    input                    clk,
    input                    rst_n,
    input                    in_valid,
    input                    in_last,
    input      signed [7:0]  score,
    input      signed [7:0]  thr,
    input      signed [7:0]  a,
    input      signed [7:0]  b,
    output                   out_valid,
    output     signed [23:0] out_sum,
    output reg [6:0]         out_nnz
);
    wire g_valid, g_last, g_keep;

    score_gate u_gate (
        .clk(clk), .rst_n(rst_n),
        .in_valid(in_valid), .in_last(in_last), .score(score), .thr(thr),
        .g_valid(g_valid), .g_last(g_last), .g_keep(g_keep));

    // delay line: align operands with the gate decision
    reg signed [7:0] a_d1, b_d1;
    reg signed [7:0] a_d2, b_d2;
    always @(posedge clk) begin
        a_d1 <= a;
        b_d1 <= b;
        a_d2 <= a_d1;
        b_d2 <= b_d1;
    end

    wire signed [7:0] a_gated = g_keep ? a_d2 : 8'sd0;

    dot_acc u_acc (
        .clk(clk), .rst_n(rst_n),
        .in_valid(g_valid), .in_last(g_last),
        .a(a_gated), .b(b_d2),
        .out_valid(out_valid), .out_sum(out_sum));

    // kept-element counter (aligned with out_valid)
    reg [6:0] nnz;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            nnz <= 0; out_nnz <= 0;
        end else if (g_valid) begin
            if (g_last) begin
                out_nnz <= nnz + {6'd0, g_keep};
                nnz     <= 0;
            end else
                nnz <= nnz + {6'd0, g_keep};
        end
    end
endmodule
