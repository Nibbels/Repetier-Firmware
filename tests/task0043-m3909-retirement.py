"""Temporary source-extraction comparison for the owner-authorized M3909 removal.

Reuse the integrated CU034 dispatch/receive/deadline regression unchanged
apart from the retired route's oracle and specific wire cases. No production
edits, second parser or retained compatibility command. Retire this overlay
when the shared CU034 fixture is migrated in the serialized production change.
"""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def replace(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new, 1)


def candidate(fw):
    dispatch = (fw / "GCodeCommands.cpp").read_text()
    header = (fw / "GCodeCommands.h").read_text()
    motion = (fw / "GCodeMotion.cpp").read_text()
    dispatch = replace(dispatch, "    case 3909: return setSenseOffsetParameters(com);\n", "")
    header = replace(header, "void setSenseOffsetParameters(GCode* pCommand);\n", "")
    first = motion.index("void setSenseOffsetParameters(")
    last = motion.index("void setDigitFlowParameters(", first)
    motion = motion[:first] + motion[last:]
    for source in (dispatch, header, motion):
        assert "setSenseOffsetParameters" not in source
    return {"GCodeCommands.cpp": dispatch, "GCodeCommands.h": header,
            "GCodeMotion.cpp": motion}


def fixture(source):
    source = replace(source, " STUB1(setSenseOffsetParameters)", "")
    source = replace(source, '{3909,"setSenseOffsetParameters"},', "")
    # Extend the actual CU034 wire builders, not the parser. Other calls
    # retain exactly their original default flags and byte sequence.
    source = replace(source,
        "uint16_t line = 0, bool x = false) {",
        "uint16_t line = 0, bool x = false, uint8_t ps = 0, int32_t p = 0, int32_t s = 0) {")
    source = replace(source,
        "word(b, uint16_t(0x80 | (g?4:2) | (v2?0x1000:0) | (line?1:0) | (x?8:0)));",
        "assert(!ps || v2);assert(ps<=3);\n    word(b, uint16_t(0x80 | (g?4:2) | (v2?0x1000:0) | (line?1:0) | (x?8:0) | ((ps&1)?0x800:0) | ((ps&2)?0x400:0)));")
    source = replace(source,
        "    unsigned a=0,c=0; for(auto v:b)",
        """    const auto signedWord = [&](int32_t v) {
        word(b,uint16_t(v));word(b,uint16_t(uint32_t(v)>>16));
    };
    if(ps&2)signedWord(s); // Binary V2 S precedes P, independent wire oracle
    if(ps&1)signedWord(p);
    unsigned a=0,c=0; for(auto v:b)""")
    source = replace(source,
        "uint16_t line, bool x = false) {\n    if(!format){rawAscii(numbered(line,std::string(g?\"G\":\"M\")+std::to_string(n)+(x?\" X1\":\"\")));return;}\n    auto b=binary(format==2,g,n,line,x);",
        """uint16_t line, bool x = false, uint8_t ps = 0, int32_t p = 0, int32_t s = 0) {
    if(!format){
        auto cmd=std::string(g?"G":"M")+std::to_string(n)+(x?" X1":"");
        if(ps&1)cmd+=" P"+std::to_string(p);
        if(ps&2)cmd+=" S"+std::to_string(s);
        rawAscii(numbered(line,cmd));return;
    }
    auto b=binary(format==2,g,n,line,x,ps,p,s);""")
    anchor = "static void wireContract(unsigned format) {"
    source = replace(source, anchor, r'''// M3909 is unknown in healthy ordinary dispatch, not a bypass of the
// existing transport, settings, Stop or terminal admission guards.
static void retiredSenseOffsetWire(){
    struct Argument {uint8_t flags;int32_t p,s;};
    const Argument rows[]={{0,0,0},{1,0,0},{1,7500,0},{1,-1,0},{1,32768,0},
        {2,0,1},{2,0,300},{2,0,0},{2,0,301},{3,7500,180},{3,-1,-1},{3,11000,300}};
    unsigned cases=0;
    for(unsigned format:{0U,2U})for(const auto& row:rows){
        reset();
        wire(format,false,3909,1,false,row.flags,row.p,row.s);
        auto* c=GCodeInput::peekCurrentCommand();
        assert(c&&c->hasM()&&c->M==3909&&c->hasP()==bool(row.flags&1)&&c->hasS()==bool(row.flags&2));
        if(row.flags&1)assert(c->P==row.p);
        if(row.flags&2)assert(c->S==row.s);
        received(1,false);
        assert(!queueCalls&&!stops&&motorsOn&&heatersOn&&!allSwitchedOff);
        reset();settingsBlocked=true;
        wire(format,false,3909,1,false,row.flags,row.p,row.s);
        Commands::commandLoop();
        assert(replies==ack(1)+"Error:EEPROM settings not acknowledged\r\n"&&!active()&&!effect&&!GCodeInput::peekCurrentCommand());
        reset();stopped=true;
        wire(format,false,3909,1,false,row.flags,row.p,row.s);
        assert(replies==ack(1)&&!GCodeInput::peekCurrentCommand()&&!effect&&!active());
        cases+=3;
    }
    assert(cases==72);
    std::printf("Task0043 retired M3909: %u ASCII/V2 payload and ordinary/blocked admission cases PASS\n",cases);
}
''' + anchor)
    # Exercise the retired command across existing independent motor/heater
    # deadline orders and timer wrap; V1 cannot encode M3909.
    source = replace(source, "            command(false,3904);",
                     "            command(false,3904);\n            command(false,3909);")
    source = replace(source, "    exhaust();\n", "    exhaust();\n    retiredSenseOffsetWire();\n")
    return source


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    with TemporaryDirectory(prefix="rfx-task0043-m3909-retire-") as directory:
        root = Path(directory)
        overlay = root / "Repetier"
        private_tests = root / "tests"
        overlay.mkdir()
        private_tests.mkdir()
        changed = candidate(fw)
        for source in fw.iterdir():
            if source.name in changed:
                (overlay / source.name).write_text(changed[source.name], encoding="utf-8")
            else:
                (overlay / source.name).symlink_to(source, target_is_directory=source.is_dir())
        runner = "cu034-dispatch-contract.py"
        cpp = "cu034-dispatch-contract.cpp"
        (private_tests / runner).write_text((tests / runner).read_text(), encoding="utf-8")
        (private_tests / cpp).write_text(fixture((tests / cpp).read_text()), encoding="utf-8")
        # No writes to the checkout; every prior CU034 route/oracle remains
        # active, except the intentional removal of the M3909 handler.
        subprocess.run([sys.executable, str(private_tests / runner)],
                       env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
                       cwd=root, check=True, timeout=180)


if __name__ == "__main__":
    main()
