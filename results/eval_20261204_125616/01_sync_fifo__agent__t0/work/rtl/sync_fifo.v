// Synchronous FIFO with registered read data.
module sync_fifo #(
    parameter WIDTH = 8,
    parameter DEPTH = 8,
    parameter AW    = 3
) (
    input                  clk,
    input                  rst_n,
    input                  wr_en,
    input      [WIDTH-1:0] wr_data,
    output                 full,
    input                  rd_en,
    output reg [WIDTH-1:0] rd_data,
    output reg             rd_valid,
    output                 empty
);
    reg [WIDTH-1:0] mem [0:DEPTH-1];
    reg [AW-1:0]    wr_ptr, rd_ptr;
    reg [AW:0]      count;

    wire do_wr = wr_en && !full;
    wire do_rd = rd_en && !empty;

    assign full  = (count == DEPTH);
    assign empty = (count == 0);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wr_ptr   <= 0;
            rd_ptr   <= 0;
            count    <= 0;
            rd_valid <= 1'b0;
            rd_data  <= 0;
        end else begin
            if (do_wr) begin
                mem[wr_ptr] <= wr_data;
                wr_ptr      <= wr_ptr + 1'b1;
            end
            if (do_rd) begin
                rd_data <= mem[rd_ptr];
                rd_ptr  <= rd_ptr + 1'b1;
            end
            rd_valid <= do_rd;

            // occupancy tracking
            if (do_wr && do_rd)
                count <= count;
            else if (do_wr)
                count <= count + 1'b1;
            else if (do_rd)
                count <= count - 1'b1;
        end
    end
endmodule
