#!/usr/bin/env python3
"""Check static Guide visibility and the explicit power-up default contract."""
import re
import xml.etree.ElementTree as ET

NAMES = ["USB selected", "SNAC owns USER_IO", "No LLAPI report", "GX4000 ID2",
         "Mega Drive ID20/21", "Master System ID22", "Atari 7800 ID4", "Other LLAPI"]
GUIDE_BITS = ((10, 11, 13), (0, 14, 15))
NATIVE_BITS = (*range(1, 10), 12)


def scatter(value, bits):
    return sum(((value >> index) & 1) << bit for index, bit in enumerate(bits))


def visible(entry, mask):
    hidden = False
    while entry[0] in "Hh":
        bit = bool(mask & (1 << int(entry[1], 16)))
        hidden |= bit if entry[0] == "H" else not bit
        entry = entry[2:]
    return None if hidden else entry


def check(root):
    source = (root / "Amstrad.sv").read_text()
    entries = re.findall(r'"((?:[Hh][0-9A-F]){3}P8-,Port [12]: [^";]+;)"', source)
    assert len(entries) == 16
    native_source = re.sub(r"^[ \t]*// LLAPI12 BEGIN menu\n.*?^[ \t]*// LLAPI12 END menu\n",
                           "", source, flags=re.M | re.S)
    native_conditions = {int(bit, 16) for item in re.findall(r'"([^"\n]*;)"', native_source)
                         for bit in re.findall(r"[HhDd]([0-9A-F])", item.split(",", 1)[0])}
    assert not native_conditions & set(sum(GUIDE_BITS, ())), native_conditions
    pages = re.findall(r'"P([0-9A-F]),([^";]+);"', source)
    assert len({number for number, name in pages}) == len(pages), pages
    assert ("7", "LLAPI Inputs") in pages and ("8", "Controller Guide") in pages
    for left in range(8):
        for right in range(8):
            for native in range(1024):
                mask = scatter(native, NATIVE_BITS) | scatter(left, GUIDE_BITS[0]) | scatter(right, GUIDE_BITS[1])
                shown = [row for entry in entries if (row := visible(entry, mask))]
                assert shown == [f"P8-,Port 1: {NAMES[left]};", f"P8-,Port 2: {NAMES[right]};"]
    assert "Sampled before OSD opened:" in source
    assert "LLAPI 1.2 - Default On" in source and "LLAPI Active" not in source
    for port,hi,lo in ((1,46,45),(2,48,47)):
        assert f"P7O[{hi}:{lo}],Port {port},GX4000 LLAPI 1/2,GX4000 LLAPI 2/1,Digital LLAPI raw,USB;" in source
    assert "H3P3O[58:56],Display,Color,Green,Amber,Cyan,White (MM-12);" in source
    launcher = ET.parse(root / "llapi/GX4000_LLAPI12_Experimental.mgl").getroot()
    original = ET.parse(root / "docs/GX4000.mgl").getroot()
    assert launcher.tag == "mistergamedescription"
    assert [item.tag for item in launcher] == ["rbf", "setname", "option"]
    assert launcher.find("rbf").text == "_SNAC+LLAPI Enhanced/_Experimental/GX4000_LLAPI12_Experimental"
    assert launcher.find("setname").text == "GX4000_LLAPI12_Experimental"
    assert launcher.find("setname").attrib == {"same_dir": "1"}
    assert launcher.find("option").attrib == original.find("option").attrib == {
        "page": "Hardware", "name": "Plus model", "value": "GX4000"}
    assert "P1,Hardware;" in source
    assert "P1O[34:33],Plus model,Off,GX4000,6128+,464+;" in source
    assert "wire plus_gx4000 = (plus_model == 2'b01);" in source
    return "PASS GX4000 menu/MGL: default0 LLAPI/native-ID, profiles45:48 distinct from Display56:58; Guide64 states across1024 native masks including bit12; separate pages7/8; exclusive launcher selects native GX4000 option1"
