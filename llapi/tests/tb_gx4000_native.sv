// SPDX-License-Identifier: GPL-2.0-or-later
`timescale 1ns/1ps
module tb_gx4000_native;
    reg clk=0; always #5 clk=~clk;
    reg [63:0] status=0;
    reg reset_apply=0;
    reg fn_toggle=0,cpr_apply=0,cpr_image_valid=0,sna_download=0,sna_header_wr=0,sna_prepare=0;
    reg [7:0] sna_addr=0,sna_data=0;
    wire [1:0] plus_model,plus_model_requested;
    wire [63:0] status_in;
    wire status_set;
    plus_load_model model(.*);
    reg [6:0] USER_IN=7'h7f,llapi_user_out=7'h25;
    reg OSD_STATUS=0;
    reg [6:0] joy1_usb=7'h51,joy2_usb=7'h26,amouse_dout=7'h42;
    reg [5:0] llapi_guide_state=0;
    reg en270p=0,plus_mode=0,plus_has_fdc=0,plus_has_tape=0,sna_unavailable=0;
    reg apply_pending=0,dandanator_attached=0,classic_requested=0;
    wire [15:0] native_status_menumask;
    plus_menu_capability_mask capabilities(.*,.status_menumask(native_status_menumask));
    localparam [15:0] GUIDE_MASK=16'hec01;
    wire [6:0] USER_OUT,game1,game2;
    wire [15:0] status_menumask;
    wire [1:0] profile0,profile1;
    gx4000_native_routes routes(.*);
    integer checks=0;
    reg [6:0] a,b;
    reg [63:0] before_status;
    task check(input bit ok,input string why);
        checks=checks+1;if(!ok)$fatal(1,"GX4000 native: %s status=%h",why,status);
    endtask
    task tick; @(negedge clk);endtask
    initial begin
        #1;check(profile0==0 && profile1==0 && USER_OUT==llapi_user_out,"status0 selects LLAPI in both ports");
        check(game1==joy1_usb && game2==joy2_usb,"native USB routing without compatible reports");
        for(integer p=0;p<16;p=p+1)
            for(integer snac=0;snac<4;snac=snac+1)
                for(integer swap=0;swap<2;swap=swap+1)
                    for(integer mouse=0;mouse<2;mouse=mouse+1)
                      for(integer display=0;display<8;display=display+1)begin
                        status=0;status[48:45]=p;status[58:56]=display;
                        status[62:61]=snac;status[18]=swap;status[21]=mouse;
                        #1;
                        check(profile0==p%4 && profile1==p/4,"manual fields do not overlap native controls");
                        check(USER_OUT==((snac!=0 || p==15)?7'h7f:llapi_user_out),"single USER_IO owner and USB release");
                        if(snac==0 || snac==3)begin
                            a=swap?joy2_usb:joy1_usb;b=swap?joy1_usb:joy2_usb;
                            check(game1==((mouse?amouse_dout:0)|a) && game2==b,"native mouse OR and swap");
                        end
                    end
        // Exercise the real capability producer for every input combination,
        // including the new requested-machine mask bit12. Every Guide state
        // must preserve the native result and use only its constant-zero bits.
        for(integer native=0;native<256;native=native+1)begin
            {en270p,plus_mode,plus_has_fdc,plus_has_tape,sna_unavailable,
             apply_pending,dandanator_attached,classic_requested}=native;
            for(integer guide=0;guide<64;guide=guide+1)begin
                llapi_guide_state=guide;#1;
                check((native_status_menumask & GUIDE_MASK)==0,"Guide owns only unused native mask bits");
                check((status_menumask & ~GUIDE_MASK)==native_status_menumask,"all native capability bits preserved");
                check({status_menumask[15:14],status_menumask[0],status_menumask[13],status_menumask[11:10]}==llapi_guide_state,"both Guide identities survive noncontiguous mask allocation");
                check(status_menumask[12]==classic_requested,"native requested-machine visibility remains independent");
            end
        end
        // A real native status publisher must preserve both manual selections
        // while it toggles tape sound and publishes the resulting model.
        for(integer p=0;p<16;p=p+1)
          for(integer display=0;display<8;display=display+1)begin
            status=64'hba07080000000000;status[48:45]=p;status[58:56]=display;
            status[62:61]=2;status[34:33]=p%4;before_status=status;
            reset_apply=1;tick();reset_apply=0;#1;
            check(plus_model==before_status[34:33],"native model changes only at reset/apply");
            fn_toggle=1;tick();fn_toggle=0;
            wait(status_set);#1;
            check(status_in[48:45]==p && status_in[62:61]==2,"native status echo preserves LLAPI and SNAC fields");
            check(status_in[58:56]==display,"native status echo preserves independent Plus Display choice");
            check(status_in[20]==!before_status[20],"native tape sound toggle still works");
            check((status_in ^ before_status)==(64'h1<<20),"native publication changes only the requested tape sound bit");
            status=status_in;repeat(6)tick();
        end
        $display("PASS GX4000 native: %0d checks; default on, USB/SNAC ownership, swap/mouse, all native masks and64 Guide states, 16 manual settings/8 Display choices through reset/apply and real native status publisher",checks);
        $finish;
    end
    initial begin #100000;$fatal(1,"native status fixture timeout");end
endmodule
