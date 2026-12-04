// Signed fixed-point multiply-accumulate (dot product of two streamed vectors).
module fxp_mac #(
    parameter AW = 24
) (
    input                       clk,
    input                       rst_n,
    input                       in_valid,
    input                       in_last,
    input      signed [7:0]     a,
    input      signed [7:0]     b,
    output reg                  out_valid,
    output reg signed [AW-1:0]  out_sum
);
    reg  signed [AW-1:0] acc;
    wire signed [15:0]   prod = a * b;
    wire signed [AW-1:0] sum  = acc + prod;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            acc       <= 0;
            out_valid <= 1'b0;
            out_sum   <= 0;
        end else begin
            out_valid <= 1'b0;
            if (in_valid) begin
                if (in_last) begin
                    out_sum   <= sum;
                    out_valid <= 1'b1;
                    acc       <= 0;
                end else begin
                    acc <= sum;
                end
            end
        end
    end
endmodule
