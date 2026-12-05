// SPDX-License-Identifier: GPL-2.0-or-later
// Real production engine/adapter/mailbox/decoder driven through public pins.
`timescale 1ps/1ps
module tb_gx4000_serial_bridge #(parameter integer CORE_HALF_PS=7813);
    reg clk_50=0,clk_sys=0,reset=1,snac_active=0,osd_open=0,vblank=0;
    always #10000 clk_50=!clk_50;
    always #(CORE_HALF_PS) clk_sys=!clk_sys;
    wire [6:0] user_out,user_in;
    wire p0_latch,p0_data,p1_latch,p1_data;
    assign user_in=user_out & {1'b1,p1_data,p1_latch,2'b11,p0_data,p0_latch};
    reg [1:0] profile_0=0,profile_1=0;
    reg [6:0] usb_joy_0=7'h53,usb_joy_1=7'h2c;
    wire [6:0] joy_0,joy_1;
    wire [1:0] connected;
    wire [5:0] guide_state;
    gx4000_llapi_bridge dut(.*);
    llapi_test_peer peer0(.clk(clk_50),.host_latch(user_out[0]),.host_data(user_out[1]),
        .release_latch(p0_latch),.release_data(p0_data));
    llapi_test_peer peer1(.clk(clk_50),.host_latch(user_out[4]),.host_data(user_out[5]),
        .release_latch(p1_latch),.release_data(p1_data));
    integer checks=0,atomic_checks=0,completed_reports=0,requested_reports=0;
    reg [3:0] connection_states_seen=0;
    reg monitor=0,pending0=0,pending1=0;
    reg [6:0] old0=0,old1=0,next0=0,next1=0;
    reg run0=0,run1=0,busy0=0,busy1=0;
    reg [103:0] feed0=0,feed1=0,active0=0,active1=0;
    integer revision0=0,revision1=0,active_revision0=0,active_revision1=0;
    integer done_revision0=-1,done_revision1=-1;
    initial forever begin
        wait(run0);busy0=1;active0=feed0;active_revision0=revision0;
        peer0.exchange(active0);
        busy0=0;done_revision0=active_revision0;completed_reports=completed_reports+1;
        @(negedge clk_50);
    end
    initial forever begin
        wait(run1);busy1=1;active1=feed1;active_revision1=revision1;
        peer1.exchange(active1);
        busy1=0;done_revision1=active_revision1;completed_reports=completed_reports+1;
        @(negedge clk_50);
    end
    function automatic [103:0] frame(input [7:0] id,input [23:0] keys,input [7:0] hat);
        frame={hat,64'h17365879abcd00ff,keys,id};
    endfunction
    task automatic ticks(input integer n);repeat(n)@(negedge clk_50);endtask
    task automatic stop0;run0=0;wait(!busy0);endtask
    task automatic stop1;run1=0;wait(!busy1);endtask
    task automatic stop_both;fork stop0();stop1();join endtask
    task automatic check(input logic condition,input string description);
        checks=checks+1;
        if(condition!==1'b1)$fatal(1,"GX4000 serial: %s connected=%b joys=%h/%h guide=%h",
                                  description,connected,joy_0,joy_1,guide_state);
    endtask
    task automatic pins_released;
        check((user_out & 7'h7b)===7'h7b,"serial and unused pins released");
    endtask
    task automatic bank(input [1:0] expected_connected);
        check(connected===expected_connected,"expected manual ownership");
        case(expected_connected)
            0:check(joy_0===usb_joy_0 && joy_1===usb_joy_1,"both native USB slots");
            1:check(joy_0===old0 && joy_1===usb_joy_0,"port1 plus first USB");
            2:check(joy_0===usb_joy_0 && joy_1===old1,"port2 stays player2");
            3:check(joy_0===old0 && joy_1===old1,"both physical ports");
        endcase
    endtask
    always @(negedge clk_sys) if(monitor)begin
        case(connected)
            0:check(joy_0===usb_joy_0 && joy_1===usb_joy_1,"atomic no-report USB route");
            1:begin
                check(joy_0===old0 || (pending0 && joy_0===next0),"coherent port1 report");
                check(joy_1===usb_joy_0,"port1 USB fallback");
            end
            2:begin
                check(joy_1===old1 || (pending1 && joy_1===next1),"coherent port2 report");
                check(joy_0===usb_joy_0,"port2 USB fallback");
            end
            3:begin
                check(joy_0===old0 || (pending0 && joy_0===next0),"coherent port1 identity/buttons/HAT");
                check(joy_1===old1 || (pending1 && joy_1===next1),"coherent port2 identity/buttons/HAT");
            end
            default:$fatal(1,"unknown ownership");
        endcase
        check(user_out[6]===1'b1 && user_out[3]===1'b1,"unused pins released");
        connection_states_seen[connected]=1'b1;atomic_checks=atomic_checks+1;
    end
    task automatic report0(input [103:0] payload,input [6:0] wanted,input bit valid);
        next0=wanted;pending0=1;feed0=payload;revision0=revision0+1;run0=1;
        wait(done_revision0>=revision0);ticks(20);
        check(connected[0]===valid,"port1 validity/manual ID");
        if(valid)check(joy_0===wanted,"port1 exact report");
        old0=valid?wanted:0;pending0=0;requested_reports=requested_reports+1;
    endtask
    task automatic report1(input [103:0] payload,input [6:0] wanted,input bit valid);
        next1=wanted;pending1=1;feed1=payload;revision1=revision1+1;run1=1;
        wait(done_revision1>=revision1);ticks(20);
        check(connected[1]===valid,"port2 validity/manual ID");
        if(valid)check(joy_1===wanted,"port2 exact report");
        old1=valid?wanted:0;pending1=0;requested_reports=requested_reports+1;
    endtask
    initial begin
        ticks(8);bank(0);pins_released();check(guide_state==={3'd2,3'd2},"default on waits for reports, not USB selected");
        reset=0;ticks(20);monitor=1;
        // No menu write or enable action: profile0 is the power-up default.
        fork
            report0(frame(2,24'h01,1),7'h19,1);
            report1(frame(2,24'h02,5),7'h26,1);
        join
        bank(3);check(guide_state==={3'd3,3'd3},"both GX4000 identities");
        fork
            report0(frame(20,24'hff,0),0,0);
            report1(frame(2,24'h01,2),7'h11,1);
        join
        bank(2);check(profile_0===0 && guide_state[2:0]===4,"MD detection cannot select another profile");
        monitor=0;profile_0=1;profile_1=2;ticks(10);old0=0;old1=7'h11;bank(2);monitor=1;
        fork
            report0(frame(2,24'h01,6),7'h22,1);
            report1(frame(22,24'h07,0),7'h78,1);
        join
        bank(3);check(guide_state==={3'd5,3'd3},"manual swap and raw SMS identity");
        fork
            report0(frame(2,24'h02,16),7'h10,1);
            report1(frame(4,24'h04,255),7'h40,1);
        join
        bank(3);check(guide_state[5:3]===6,"Atari identity informational");
        fork
            report0(frame(2,0,8),0,1);
            report1(frame(47,0,255),0,1);
        join
        bank(3);check(joy_0===0 && joy_1===0,"neutral valid reports suppress held USB keys");
        check(profile_1===2 && guide_state[5:3]===7,"unknown valid ID cannot alter raw profile");

        stop1();peer1.prepare_status();peer1.status_bytes(frame(2,24'hffffff,0),2);
        ticks(100);bank(3);ticks(60000);
        check(!connected[1],"partial report timeout releases ownership");old1=0;bank(1);
        fork
            report0(frame(2,24'h02,8),7'h10,1);
            report1(frame(2,24'h04,7),7'h4a,1);
        join
        bank(3);usb_joy_0=7'h23;usb_joy_1=7'h56;ticks(10);bank(3);
        stop_both();ticks(900000);old0=0;old1=0;bank(0);
        check(guide_state==={3'd2,3'd2},"disconnect clears report identities");

        snac_active=1;ticks(10);bank(0);pins_released();check(guide_state==={3'd1,3'd1},"SNAC ownership visible");
        snac_active=0;ticks(20);bank(0);check(guide_state==={3'd2,3'd2},"SNAC exit requires fresh reports");
        fork
            report0(frame(2,24'h01,8),7'h20,1);
            report1(frame(22,0,8),0,1);
        join
        bank(3);stop_both();osd_open=1;ticks(8);bank(0);
        check(user_out===7'h7f && guide_state==={3'd5,3'd3},"OSD releases pins and retains pre-OSD identities");
        check(profile_0===1 && profile_1===2,"OSD cannot rewrite manual selections");
        old0=0;old1=0;osd_open=0;ticks(40);bank(0);
        fork
            report0(frame(2,0,8),0,1);
            report1(frame(22,1,8),7'h10,1);
        join
        bank(3);stop_both();reset=1;ticks(8);old0=0;old1=0;bank(0);pins_released();
        reset=0;ticks(40);bank(0);profile_0=3;profile_1=2;
        report1(frame(2,24'h04,8),7'h40,1);
        bank(2);check(guide_state[2:0]===0,"manual USB releases port1");
        stop1();profile_1=3;ticks(8);old1=0;bank(0);pins_released();
        check(guide_state==0 && connection_states_seen===4'b1111 && requested_reports==17 && completed_reports>=requested_reports && atomic_checks>10000,"non-vacuous default/serial/ownership coverage");
        $display("PASS GX4000 serial: half=%0dps; %0d requested reports, %0d completed, %0d atomic checks; default on/manual/USB/SNAC/Guide/timeout/OSD/reset",CORE_HALF_PS,requested_reports,completed_reports,atomic_checks);
        $finish;
    end
    initial begin #350000000000;$fatal(1,"GX4000 serial fixture timeout");end
endmodule
