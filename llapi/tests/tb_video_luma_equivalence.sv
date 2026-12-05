// SPDX-License-Identifier: GPL-2.0-or-later
`timescale 1ns/1ps
// Exhaust binary colours/options and compare the entire original converter's
// outputs and observable pixel state on identical enable/blank/mode traces.
module tb_video_luma_equivalence;
reg clk=0;
always #5 clk=~clk;
reg ce_16=0, hq2x=0, pixel_rate_select=0, plus_mode=0;
reg pixel_vblank=0, plus_full_pixel=0, plus_full_vblank=0;
reg [1:0] mode=0;
reg [2:0] mix=0;
reg [3:0] r4=0,g4=0,b4=0;
reg hs=0,vs=0,hbl=0,vbl=0;
wire ce,ce_ref;
wire [23:0] rgb,rgb_ref;
wire [3:0] meta,meta_ref;
amstrad_video_color dut(
    .CLK_VIDEO(clk),.ce_16(ce_16),.hq2x(hq2x),.pixel_rate_select(pixel_rate_select),
    .plus_mode(plus_mode),.pixel_vblank(pixel_vblank),.plus_full_pixel(plus_full_pixel),
    .plus_full_vblank(plus_full_vblank),.mode(mode),.mix(mix),.r4(r4),.g4(g4),.b4(b4),
    .hs(hs),.vs(vs),.hbl(hbl),.vbl(vbl),.ce_pix(ce),
    .R_out(rgb[23:16]),.G_out(rgb[15:8]),.B_out(rgb[7:0]),
    .HSync(meta[3]),.VSync(meta[2]),.HBlank(meta[1]),.VBlank(meta[0]));
amstrad_video_color_reference reference(
    .CLK_VIDEO(clk),.ce_16(ce_16),.hq2x(hq2x),.pixel_rate_select(pixel_rate_select),
    .plus_mode(plus_mode),.pixel_vblank(pixel_vblank),.plus_full_pixel(plus_full_pixel),
    .plus_full_vblank(plus_full_vblank),.mode(mode),.mix(mix),.r4(r4),.g4(g4),.b4(b4),
    .hs(hs),.vs(vs),.hbl(hbl),.vbl(vbl),.ce_pix(ce_ref),
    .R_out(rgb_ref[23:16]),.G_out(rgb_ref[15:8]),.B_out(rgb_ref[7:0]),
    .HSync(meta_ref[3]),.VSync(meta_ref[2]),.HBlank(meta_ref[1]),.VBlank(meta_ref[0]));

integer exhaustive=0,cycle_checks=0,xz_checks=0,enabled=0,disabled=0;
integer weighted,y,red,green,blue;
reg [15:0] expected_sum;
reg [23:0] expected_rgb;

task automatic compare_cycle;
    begin
        if ({ce,rgb,meta,dut.plus_rgb,dut.vbl_mask,dut.plus_full_rgb,dut.ce_pix_fs} !==
            {ce_ref,rgb_ref,meta_ref,reference.plus_rgb,reference.vbl_mask,reference.plus_full_rgb,reference.ce_pix_fs})
            $fatal(1,"Converter output/state divergence at cycle %0d",cycle_checks);
        if ({dut.px_plus,dut.R_plus,dut.G_plus,dut.B_plus} !==
            {reference.px_plus,reference.R_plus,reference.G_plus,reference.B_plus})
            $fatal(1,"Combinational luma/mix divergence at cycle %0d",cycle_checks);
        cycle_checks=cycle_checks+1;
    end
endtask

task automatic drive_controls(input integer n,route,md);
    begin
        @(negedge clk);
        ce_16=(n%4==0);
        hq2x=(route==1); pixel_rate_select=(route==2);
        mode=md;
        // All transitions also occur on disabled clocks; Plus eligibility,
        // raw vblank, sync and mode switches overlap in the same trace.
        plus_mode=((n/5)%2); pixel_vblank=((n/7)%2);
        plus_full_pixel=((n/11)%2); plus_full_vblank=((n/13)%2);
        hs=((n/17)%2); vs=(n%128<12); hbl=(n%19<3); vbl=(n%31<5);
        r4=n*7+n/4; g4=n*3+n/7; b4=n*11+n/13;
        mix=n%8;
    end
endtask

initial begin
    for(integer colour=0;colour<4096;colour=colour+1) begin
        for(integer option_n=0;option_n<8;option_n=option_n+1) begin
            drive_controls(exhaustive,0,2);
            r4=colour[11:8]; g4=colour[7:4]; b4=colour[3:0]; mix=option_n;
            #1;
            // Independent arithmetic oracle uses the original byte expansion
            // and weights, not the new nibble-table constants.
            red=17*r4; green=17*g4; blue=17*b4;
            weighted=59*red+177*green+20*blue; y=weighted/256;
            expected_sum=weighted;
            case(option_n)
                2: begin red=0; green=y; blue=0; end
                3: begin red=y; green=y-weighted/1024; blue=0; end
                4: begin red=0; green=y; blue=y; end
                5: begin red=y; green=y; blue=y; end
                default: begin end
            endcase
            expected_rgb={red[7:0],green[7:0],blue[7:0]};
            if (dut.px_plus !== expected_sum || {dut.R_plus,dut.G_plus,dut.B_plus} !== expected_rgb)
                $fatal(1,"Arithmetic mismatch at RGB=%h option=%0d",colour,option_n);
            if (ce === 1'b1) enabled=enabled+1;
            if (ce === 1'b0) disabled=disabled+1;
            @(posedge clk); #1; compare_cycle();
            exhaustive=exhaustive+1;
        end
    end
    // Native, HQ2x and selected-rate callers; all four modes receive several
    // frame boundaries so adaptive mode_fs/cycle state also becomes active.
    for(integer route=0;route<3;route=route+1)
        for(integer md=0;md<4;md=md+1)
            for(integer n=0;n<1024;n=n+1) begin
                drive_controls(n,route,md);
                @(posedge clk); #1; compare_cycle();
            end
    // Additional X/Z probes retain the original arithmetic unknown result;
    // this is not a claim of exhaustive four-state input-space coverage.
    for(integer channel=0;channel<3;channel=channel+1)
        for(integer bit_n=0;bit_n<4;bit_n=bit_n+1)
            for(integer kind=0;kind<2;kind=kind+1)
                for(integer option_n=0;option_n<8;option_n=option_n+1) begin
                    drive_controls(xz_checks,0,2); mix=option_n;
                    case(channel)
                        0: r4[bit_n]=kind ? 1'bz : 1'bx;
                        1: g4[bit_n]=kind ? 1'bz : 1'bx;
                        2: b4[bit_n]=kind ? 1'bz : 1'bx;
                    endcase
                    @(posedge clk); #1; compare_cycle();
                    xz_checks=xz_checks+1;
                end
    if(exhaustive!=32768 || cycle_checks!=45248 || xz_checks!=192 || enabled==0 || disabled==0)
        $fatal(1,"Incomplete equivalence exercise");
    $display("PASS native video luma equivalence: %0d RGB/mix cases; %0d output/state cycles; %0d X/Z probes; enabled=%0d disabled=%0d",
             exhaustive,cycle_checks,xz_checks,enabled,disabled);
    $finish;
end
endmodule
