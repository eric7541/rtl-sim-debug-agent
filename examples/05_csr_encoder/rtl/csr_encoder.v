// Dense-row to CSR stream encoder.
// Emits (value, column) for every non-zero element and, at the end of each row,
// the CSR row pointer (cumulative number of non-zeros up to and including that row).
module csr_encoder #(
    parameter DW = 8,
    parameter CW = 6,
    parameter PW = 12
) (
    input               clk,
    input               rst_n,
    input               clear,      // start a new matrix (row pointer restarts at 0)
    input               in_valid,
    input               in_last,    // last element of the current row
    input      [DW-1:0] in_data,
    output reg          nz_valid,
    output reg [DW-1:0] nz_data,
    output reg [CW-1:0] nz_col,
    output reg          row_valid,
    output reg [PW-1:0] row_ptr
);
    reg [CW-1:0] col;
    reg [PW-1:0] nnz_total;

    wire          is_nz    = in_valid && (in_data != 0);
    wire [PW-1:0] nnz_next = nnz_total + {{(PW-1){1'b0}}, is_nz};

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            col       <= 0;
            nnz_total <= 0;
            nz_valid  <= 1'b0;
            nz_data   <= 0;
            nz_col    <= 0;
            row_valid <= 1'b0;
            row_ptr   <= 0;
        end else begin
            nz_valid  <= is_nz && !clear;
            row_valid <= in_valid && in_last && !clear;
            if (clear) begin
                col       <= 0;
                nnz_total <= 0;
            end else if (in_valid) begin
                nz_data   <= in_data;
                nz_col    <= col;
                nnz_total <= nnz_next;
                col       <= in_last ? {CW{1'b0}} : col + 1'b1;
                if (in_last)
                    row_ptr <= nnz_total;
            end
        end
    end
endmodule
