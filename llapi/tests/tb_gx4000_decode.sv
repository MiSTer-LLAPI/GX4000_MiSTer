// SPDX-License-Identifier: GPL-2.0-or-later
`timescale 1ns/1ps
module tb_gx4000_decode;
    reg [1:0] profile;
    reg [7:0] controller_type, buttons;
    reg [3:0] hat_directions;
    wire [6:0] joy;
    wire supported;
    gx4000_llapi_decode dut(.*);
    integer checks=0;
    reg valid;
    reg [6:0] expected;
    task check(input bit good);
        checks=checks+1;
        if(!good) $fatal(1,"GX4000 decode profile=%d ID=%h keys=%h hat=%h joy=%h expected=%h supported=%b",profile,controller_type,buttons,hat_directions,joy,expected,supported);
    endtask
    initial begin
        // Exhaust every identity and report byte: no ID may choose a layout.
        for(integer p=0;p<4;p=p+1)
            for(integer id=0;id<256;id=id+1)
                for(integer keys=0;keys<256;keys=keys+1) begin
                    profile=p;controller_type=id;buttons=keys;hat_directions=4'b1001;
                    #1;
                    valid=(p==2) ? (id!=0 && id!=241 && id!=254 && id!=255) : (p!=3 && id==2);
                    expected=0;
                    if(valid) begin
                        expected=7'h09;
                        case(p)
                            0: begin if(keys&1)expected=expected|7'h10;if(keys&2)expected=expected|7'h20;end
                            1: begin if(keys&1)expected=expected|7'h20;if(keys&2)expected=expected|7'h10;end
                            2: begin if(keys&1)expected=expected|7'h10;if(keys&2)expected=expected|7'h20;if(keys&4)expected=expected|7'h40;end
                        endcase
                    end
                    check(supported===valid && joy===expected);
                end
        profile=0;controller_type=2;buttons=0;
        for(integer dirs=0;dirs<16;dirs=dirs+1)begin
            hat_directions=dirs;expected=dirs;#1;check(joy===expected && supported);
        end
        $display("PASS GX4000 decoder: %0d cases; all profiles/IDs/bytes; explicit 1/2 versus 2/1, raw3, USB and neutral",checks);
        $finish;
    end
endmodule
