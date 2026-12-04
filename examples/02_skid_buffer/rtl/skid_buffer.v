// Valid/ready skid buffer: registers the forward path and breaks the
// combinational ready path between downstream and upstream.
module skid_buffer #(
    parameter W = 8
) (
    input          clk,
    input          rst_n,
    // upstream
    input          in_valid,
    output         in_ready,
    input  [W-1:0] in_data,
    // downstream
    output         out_valid,
    input          out_ready,
    output [W-1:0] out_data
);
    reg [W-1:0] main_q, skid_q;
    reg         main_v, skid_v;

    // accept a new word as soon as downstream is draining (better throughput)
    assign in_ready  = !skid_v || out_ready;
    assign out_valid = main_v;
    assign out_data  = main_q;

    wire in_fire  = in_valid  && in_ready;
    wire out_fire = out_valid && out_ready;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            main_v <= 1'b0;
            skid_v <= 1'b0;
            main_q <= 0;
            skid_q <= 0;
        end else if (out_fire || !main_v) begin
            // main register is free to load this cycle
            if (skid_v) begin
                main_q <= skid_q;
                main_v <= 1'b1;
                skid_v <= 1'b0;
            end else if (in_fire) begin
                main_q <= in_data;
                main_v <= 1'b1;
            end else begin
                main_v <= 1'b0;
            end
        end else begin
            // main register is stalled: park an incoming word in the skid register
            if (in_fire) begin
                skid_q <= in_data;
                skid_v <= 1'b1;
            end
        end
    end
endmodule
