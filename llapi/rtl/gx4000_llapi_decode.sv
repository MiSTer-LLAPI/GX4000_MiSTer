// SPDX-License-Identifier: GPL-2.0-or-later
// Manual raw-report layouts. GX4000 identity 2 is documented by Bliss-Box;
// the physical button numbering/order still requires an adapter hardware test.
// Native CPC word: Fire3, Fire2, Fire1, Up, Down, Left, Right.
module gx4000_llapi_decode (
    input wire [1:0] profile,
    input wire [7:0] controller_type, buttons,
    input wire [3:0] hat_directions,
    output reg [6:0] joy,
    output reg supported
);
    always @* begin
        supported = 0;
        joy = 0;
        case (profile)
            2'd0: begin // Power-up default: GX4000, report buttons 1/2.
                supported = controller_type == 8'd2;
                joy = {1'b0, buttons[1:0], hat_directions};
            end
            2'd1: begin // Explicit manual reversal, never chosen by detection.
                supported = controller_type == 8'd2;
                joy = {1'b0, buttons[0], buttons[1], hat_directions};
            end
            2'd2: begin // Generic digital report; no model-specific promises.
                supported = controller_type != 8'h00 && controller_type != 8'hf1
                         && controller_type != 8'hfe && controller_type != 8'hff;
                joy = {buttons[2:0], hat_directions};
            end
            default: begin end // 3: USB selected.
        endcase
        if (!supported) joy = 0;
    end
endmodule
