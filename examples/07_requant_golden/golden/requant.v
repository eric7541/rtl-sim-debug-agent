// Requantisation stage after the attention MAC:  y = clip(round(x * M / 2^S)).
// Must be bit-exact with the software quantised model (see tb/vectors).
module requant #(
    parameter [7:0] M = 8'd13,
    parameter       S = 5
) (
    input                    clk,
    input                    rst_n,
    input                    in_valid,
    input      signed [15:0] x,
    output reg               out_valid,
    output reg signed [7:0]  y
);
    localparam [S-1:0] HALF = 1 << (S - 1);

    // stage 1: multiply
    reg signed [23:0] p;
    reg               v1;

    // stage 2: round half to even, then clip to the symmetric range [-127, 127]
    wire signed [23:0] q        = p >>> S;                 // floor(p / 2^S)
    wire        [S-1:0] r       = p[S-1:0];                // remainder
    wire               round_up = (r > HALF) || (r == HALF && q[0]);
    wire signed [23:0] rounded  = q + {23'd0, round_up};

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            p <= 0; v1 <= 1'b0; out_valid <= 1'b0; y <= 0;
        end else begin
            v1 <= in_valid;
            if (in_valid)
                p <= x * $signed({1'b0, M});
            out_valid <= v1;
            if (v1) begin
                if (rounded > 24'sd127)
                    y <= 8'sd127;
                else if (rounded < -24'sd127)
                    y <= -8'sd127;
                else
                    y <= rounded[7:0];
            end
        end
    end
endmodule
