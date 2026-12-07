#!/usr/bin/env python3
"""Actual-source typed flash messages: wrapper forwarding and source guard.

The AVR alias const char* cannot distinguish RAM from PROGMEM. The API contract
is still static near-flash text; existing LCD and AVR replays cover access.
"""
from pathlib import Path
import os
import re
import subprocess
from tempfile import TemporaryDirectory

fw = Path(__file__).resolve().parents[1] / "Repetier"
h = (fw / "Ui.h").read_text()
owner = (fw / "PanelMessages.cpp").read_text()
names = ("showMessage", "showError", "showWarning", "showInformation", "showMyPage", "showAbortScanReason")
api = r"\b(?:void\s+(?:UIDisplay::)?(?:" + "|".join(names) + r")\s*\([^)]*\))"
for path in fw.rglob("*"):
    if path.suffix not in (".h", ".cpp", ".ino", ".c") or not path.is_file():
        continue
    text = path.read_text(errors="strict")
    # Match signatures and actual call arguments; do not constrain unrelated
    # menu/action pointer casts or the legitimate integer-to-flash conversion.
    for sig in re.findall(api, text):
        assert "void*" not in sig.replace(" ", ""), (path, sig)
    for call in re.findall(r"\b(?:"+"|".join(names)+r")\s*\((?:[^()]|\([^()]*\))*\)", text):
        assert not re.search(r"\(\s*(?:const\s+)?void\s*\*\s*\)", call), (path, call)
    if path.name in ("Eeprom.h","EepromZoneRuntime.cpp"):
        assert not re.search(r"const\s+void\s*\*\s*(?:EEPROM::)?recoveryDialogTag", text)
    if path.name in ("Ui.h","UiFormatting.cpp"):
        assert not re.search(r"const\s+void\s*\*\s*message(?:Line[1-4])?\b",text)
        assert not re.search(r"setStatus\(\s*char\s*\*",text)

def one(pattern, text):
    hits = re.findall(pattern, text, re.M)
    assert len(hits) == 1, (pattern, hits)
    return hits[0]

message = one(r"^\s*(void showMessage\([^\n]+\);)$",h)
members = [one(r"^\s*(const char\* messageLine"+str(i)+r";)$",h) for i in range(1,5)]
decls = "\n".join(one(r"^(extern void "+name+r"\([^\n]+\);)$",h)
                 for name in names[1:5])
start = owner.index("void showError(")
bodies = owner[start:]
source = r"""
#include <cassert>
#include <cstddef>
#include <type_traits>
struct UIDisplay {
""" + "\n".join(members) + "\n" + message + r"""
};
static UIDisplay uid{};
static unsigned calls;
void UIDisplay::showMessage(const char* a,const char* b,const char* c,const char* d) {
    ++calls;messageLine1=a;messageLine2=b;messageLine3=c;messageLine4=d;
}
static const char ui_text_error[]="Error";
static const char ui_text_warning[]="Warning";
static const char ui_text_information[]="Info";
""" + decls + "\n" + bodies + r"""
using Message = void (UIDisplay::*)(const char*,const char*,const char*,const char*);
using Three = void (*)(const char*,const char*,const char*);
using Four = void (*)(const char*,const char*,const char*,const char*);
static_assert(std::is_same<decltype(&UIDisplay::showMessage),Message>::value,"message signature");
static_assert(std::is_same<decltype(&showError),Three>::value,"error signature");
static_assert(std::is_same<decltype(&showWarning),Three>::value,"warning signature");
static_assert(std::is_same<decltype(&showInformation),Three>::value,"information signature");
static_assert(std::is_same<decltype(&showMyPage),Four>::value,"custom message signature");
static_assert(std::is_same<decltype(uid.messageLine1),const char*>::value &&
              std::is_same<decltype(uid.messageLine2),const char*>::value &&
              std::is_same<decltype(uid.messageLine3),const char*>::value &&
              std::is_same<decltype(uid.messageLine4),const char*>::value,"typed storage");
static_assert(!std::is_convertible<const void*,const char*>::value,"no untyped implicit conversion");
static const char a[]="EEPROM recovery", b[]="EEPROM recovery", c[]="%m1", d[]="";
void check(const char* w,const char* x,const char* y,const char* z,unsigned n) {
    assert(calls==n && uid.messageLine1==w && uid.messageLine2==x &&
           uid.messageLine3==y && uid.messageLine4==z);
}
int main() {
    // Equal text in distinct arrays must not be coalesced by the wrapper.
    assert(static_cast<const void*>(a)!=static_cast<const void*>(b));
    showError(a);check(ui_text_error,a,nullptr,nullptr,1);
    showWarning(b,c);check(ui_text_warning,b,c,nullptr,2);
    showInformation(a,c,d);check(ui_text_information,a,c,d,3);
    showMyPage(a,b,c,d);check(a,b,c,d,4);
    showMyPage(d);check(d,nullptr,nullptr,nullptr,5);
    showError(nullptr,d,c);check(ui_text_error,nullptr,d,c,6);
    showInformation(b);check(ui_text_information,b,nullptr,nullptr,7);
    showWarning(nullptr);check(ui_text_warning,nullptr,nullptr,nullptr,8);
}
"""
with TemporaryDirectory(prefix="rfx-flash-message-") as tmp:
    path=Path(tmp)/"test.cpp"
    exe=Path(tmp)/"test"
    path.write_text(source)
    subprocess.run([os.environ.get("CXX","c++"),"-std=c++11","-O2","-Wall","-Wextra","-Werror",
                    str(path),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True,timeout=10)
print("Typed flash-message API: actual wrappers, 8 pointer/default cases, production source guard PASS")
