// Exponential stage of the hardware softmax: e = round(255 * exp(-d / 32)),
// where d = (row maximum) - (score) >= 0. Implemented as a 256-entry ROM.
module softmax_exp (
    input            clk,
    input            rst_n,
    input            in_valid,
    input      [7:0] d,
    output reg       out_valid,
    output reg [7:0] e
);
    reg [7:0] lut [0:255];
    initial $readmemh("rtl/exp_lut.mem", lut);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            out_valid <= 1'b0;
            e         <= 8'd0;
        end else begin
            out_valid <= in_valid;
            if (in_valid)
                e <= lut[d];
        end
    end
endmodule
