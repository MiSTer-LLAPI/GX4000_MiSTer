#!/usr/bin/env python3
"""Check static Guide visibility and the explicit power-up default contract."""
import re
import xml.etree.ElementTree as ET

NAMES = ["USB selected", "SNAC owns USER_IO", "No LLAPI report", "GX4000 ID2",
         "Mega Drive ID20/21", "Master System ID22", "Atari 7800 ID4", "Other LLAPI"]


def visible(entry, mask):
    hidden = False
    while entry[0] in "Hh":
        bit = bool(mask & (1 << int(entry[1], 16)))
        hidden |= bit if entry[0] == "H" else not bit
        entry = entry[2:]
    return None if hidden else entry


def check(root):
    source = (root / "Amstrad.sv").read_text()
    entries = re.findall(r'"((?:[Hh][A-F]){3}P5-,Port [12]: [^";]+;)"', source)
    assert len(entries) == 16
    for left in range(8):
        for right in range(8):
            for native in range(1024):
                mask = native | (left << 10) | (right << 13)
                shown = [row for entry in entries if (row := visible(entry, mask))]
                assert shown == [f"P5-,Port 1: {NAMES[left]};", f"P5-,Port 2: {NAMES[right]};"]
    assert "Sampled before OSD opened:" in source
    assert "LLAPI 1.2 - Default On" in source and "LLAPI Active" not in source
    for port,hi,lo in ((1,57,56),(2,59,58)):
        assert f"P4O[{hi}:{lo}],Port {port},GX4000 LLAPI 1/2,GX4000 LLAPI 2/1,Digital LLAPI raw,USB;" in source
    launcher = ET.parse(root / "llapi/GX4000_LLAPI12_Experimental.mgl").getroot()
    original = ET.parse(root / "docs/GX4000.mgl").getroot()
    assert launcher.tag == "mistergamedescription"
    assert [item.tag for item in launcher] == ["rbf", "setname", "option"]
    assert launcher.find("rbf").text == "_SNAC+LLAPI Enhanced/_Experimental/GX4000_LLAPI12_Experimental"
    assert launcher.find("setname").text == "GX4000_LLAPI12_Experimental"
    assert launcher.find("setname").attrib == {"same_dir": "1"}
    assert launcher.find("option").attrib == original.find("option").attrib == {
        "page": "Hardware", "name": "Plus model", "value": "GX4000"}
    assert "P2,Hardware;" in source
    assert "P2O[34:33],Plus model,Off,GX4000,6128+,464+;" in source
    assert "wire plus_gx4000 = (plus_model == 2'b01);" in source
    return "PASS GX4000 menu/MGL: default0 LLAPI/native-ID, manual USB option3; Guide64 states across1024 native masks; exclusive launcher selects native GX4000 option1"
