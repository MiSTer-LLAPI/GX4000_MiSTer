// SPDX-License-Identifier: GPL-2.0-or-later
// Two physical LLAPI ports; native SNAC has exclusive USER_IO priority.
// Reports cross atomically, then the manual selection is decoded on clk_sys.
module gx4000_llapi_bridge (
    input wire clk_50, clk_sys,
    input wire reset, snac_active, osd_open, vblank,
    input wire [1:0] profile_0, profile_1,
    input wire [6:0] user_in,
    output wire [6:0] user_out,
    input wire [6:0] usb_joy_0, usb_joy_1,
    output reg [6:0] joy_0, joy_1,
    output wire [1:0] connected,
    output wire [5:0] guide_state
);
    wire [1:0] latch_out, data_out;
    wire [6:0] mapped_joy [0:1];
    assign user_out = {1'b1, data_out[1], latch_out[1], 1'b1,
                       osd_open, data_out[0], latch_out[0]};

    function automatic [2:0] guide_kind(input [7:0] kind);
        case (kind)
            8'd2: guide_kind = 3'd3;
            8'd20, 8'd21: guide_kind = 3'd4;
            8'd22: guide_kind = 3'd5;
            8'd4: guide_kind = 3'd6;
            default: guide_kind = 3'd7;
        endcase
    endfunction

    genvar p;
    generate for (p = 0; p < 2; p = p + 1) begin: port
        wire [1:0] selection = p == 0 ? profile_0 : profile_1;
        wire selected = selection != 2'd3;
        wire reset_request = reset || snac_active || osd_open || !selected;
        (* async_reg = "true" *) reg [1:0] source_reset = 2'b11, core_reset = 2'b11;
        always @(posedge clk_50 or posedge reset_request)
            if (reset_request) source_reset <= 2'b11;
            else source_reset <= {source_reset[0], 1'b0};
        always @(posedge clk_sys or posedge reset_request)
            if (reset_request) core_reset <= 2'b11;
            else core_reset <= {core_reset[0], 1'b0};
        (* async_reg = "true" *) reg vblank_meta, vblank_sync;
        always @(posedge clk_50 or posedge source_reset[1])
            if (source_reset[1]) begin vblank_meta <= 0; vblank_sync <= 0; end
            else begin vblank_meta <= vblank; vblank_sync <= vblank_meta; end

        wire [7:0] raw_type;
        wire [31:0] raw_buttons;
        wire report_valid, report_update, core_valid, supported;
        wire [14:0] snapshot;
        llapi_controller_port #(.EXTENDED_POLL_ACK(p == 0)) transport (
            .CLK_50M(clk_50), .ENABLE(!source_reset[1]), .LLAPI_SYNC(vblank_sync),
            .IO_LATCH_IN(user_in[p*4]), .IO_LATCH_OUT(latch_out[p]),
            .IO_DATA_IN(user_in[p*4+1]), .IO_DATA_OUT(data_out[p]),
            .LLAPI_EN(), .LLAPI_TYPE(raw_type), .LLAPI_MODES(),
            .LLAPI_BUTTONS(raw_buttons), .LLAPI_ANALOG(),
            .LLAPI_VALID(report_valid), .LLAPI_UPDATE(report_update)
        );
        // Only consumed fields cross: identity8 + three raw buttons + HAT4.
        llapi_snapshot_cdc #(.WIDTH(15)) mailbox (
            .src_clk(clk_50), .src_reset(source_reset[1]),
            .src_valid(report_valid), .src_update(report_update),
            .src_data({raw_type, raw_buttons[2:0], raw_buttons[27:24]}),
            .dst_clk(clk_sys), .dst_reset(core_reset[1]),
            .dst_valid(core_valid), .dst_update(), .dst_data(snapshot)
        );
        gx4000_llapi_decode decode (
            .profile(selection), .controller_type(snapshot[14:7]),
            .buttons({5'd0, snapshot[6:4]}), .hat_directions(snapshot[3:0]),
            .joy(mapped_joy[p]), .supported(supported)
        );
        assign connected[p] = core_valid && !core_reset[1] && supported;

        // The protocol pauses in OSD; retain the last pre-OSD identity even
        // when it does not match the user's selection. Never change profile.
        reg [2:0] last_report_kind = 3'd2;
        always @(posedge clk_sys or posedge reset)
            if (reset) last_report_kind <= 3'd2;
            else if (!selected || snac_active) last_report_kind <= 3'd2;
            else if (!osd_open) last_report_kind <= core_valid && !core_reset[1]
                ? guide_kind(snapshot[14:7]) : 3'd2;
        assign guide_state[p*3 +: 3] = snac_active ? 3'd1
            : (!selected ? 3'd0 : last_report_kind);
    end endgenerate

    // A lone physical port2 remains player2. With no compatible valid report,
    // both original USB words remain available; neutral reports own the slot.
    always @* begin
        case (connected)
            2'b11: begin joy_0 = mapped_joy[0]; joy_1 = mapped_joy[1]; end
            2'b01: begin joy_0 = mapped_joy[0]; joy_1 = usb_joy_0; end
            2'b10: begin joy_0 = usb_joy_0; joy_1 = mapped_joy[1]; end
            default: begin joy_0 = usb_joy_0; joy_1 = usb_joy_1; end
        endcase
    end
endmodule
