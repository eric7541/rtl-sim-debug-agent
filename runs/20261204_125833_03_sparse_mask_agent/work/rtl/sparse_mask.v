// Element-level dynamic sparsification of one attention row.
// Keeps score[i] when score[i] >= threshold (signed fixed-point, Q4.4),
// and reports the number of kept elements at the end of the row.
module sparse_mask #(
    parameter W  = 8,
    parameter IW = 6
) (
    input                    clk,
    input                    rst_n,
    input                    in_valid,
    input                    in_last,
    input  [W-1:0]           in_score,
    input  signed [W-1:0]    threshold,
    output reg               out_valid,
    output reg               out_keep,
    output reg signed [W-1:0] out_score,
    output reg [IW-1:0]      out_idx,
    output reg               row_done,
    output reg [IW:0]        row_nnz
);
    reg [IW-1:0] idx;
    reg [IW:0]   nnz;

    wire keep = ($signed(in_score) >= $signed(threshold));
    wire [IW:0] nnz_next = nnz + {{IW{1'b0}}, keep};

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            idx       <= 0;
            nnz       <= 0;
            out_valid <= 1'b0;
            out_keep  <= 1'b0;
            out_score <= 0;
            out_idx   <= 0;
            row_done  <= 1'b0;
            row_nnz   <= 0;
        end else begin
            out_valid <= in_valid;
            row_done  <= in_valid && in_last;
            if (in_valid) begin
                out_keep  <= keep;
                out_score <= in_score;
                out_idx   <= idx;
                if (in_last) begin
                    row_nnz <= nnz_next;
                    nnz     <= 0;
                    idx     <= 0;
                end else begin
                    nnz <= nnz_next;
                    idx <= idx + 1'b1;
                end
            end
        end
    end
endmodule
