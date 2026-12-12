"""Task0043: real status-page keys, live P and rendering while printing.

Compile actual GPIO-key mapping, action admission/dispatch, right/back handlers,
panel writers, positive selection owner and the relevant LCD fields. Electrical
debounce/repeat timing and other menu pages retain their separate UI replays.
The two supported LCD widths use the original geometry and adjustment-row text.
"""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start + len(first))]


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"review live-panel anchor {old!r}")
    return source.replace(old, new, 1)


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    ui, actions, fmt, header, menu = ((fw / name).read_text(encoding="utf-8") for name in
                                     ("Ui.cpp", "UiActions.cpp", "UiFormatting.cpp", "Ui.h", "UiMenu.h"))
    ids = "\n".join(re.findall(r"^constexpr int UI_ACTION_\w+ = \d+;", header, re.M))
    row_start = menu.rfind("    #if UI_COLS<=16", 0, menu.index("UI_PAGE4(ui_page_mod,"))
    if row_start < 0:
        raise ValueError("review adjustment-row geometry")
    row = menu[row_start:menu.index("    #endif", row_start) + len("    #endif")]
    assert row.count("UI_PAGE4(ui_page_mod,") == 2
    files = {
        "panel-geometry.inc": section(header, "#define UI_ROWS 4", "// Menu record kinds"),
        "panel-ids.inc": ids,
        "panel-keys.inc": section(ui, "int16_t UIDisplay::ui_check_keys() const", "void UIDisplay::initialize()"),
        "panel-dispatch.inc": section(actions, "void UIDisplay::mainSwitchCase(int action)", "// Direct menu commands never"),
        "panel-admission.inc": section(ui, "static bool isPanelExtrusionKey(int action)", "void UIDisplay::executeMenuCommand(int action)"),
        "panel-arrows.inc": section(ui, "void UIDisplay::rightAction()", "void UIDisplay::adjustMenuPos()"),
        "panel-writers.inc": section(actions, "void UIDisplay::senseOffsetUpAction()", "void UIDisplay::zOffsetPlusAction()"),
        # The unmodified status-page branch, with a failing boundary for menus.
        "panel-pages.inc": section(ui, "void UIDisplay::nextPreviousAction(int8_t next)",
                                   "    // Consume the key if a mode change")
                           + '    assert(false && "this fixture covers status-page navigation only");\n}\n',
        "panel-row.inc": row,
        "panel-format.inc": section(fmt, "void UIDisplay::addInt(", "const float roundingTable")
                            + section(fmt, "void UIDisplay::addStringP(", "FSTRINGVALUE(ui_text_on")
                            + section(fmt, "void UIDisplay::parse(", "// Format a complete placeholder"),
        "panel-fields.inc": section(fmt, "            if (c2 == 'S')", "            if (c2 == 'm')"),
    }
    with TemporaryDirectory(prefix="rfx-task0043-panel-live-") as temp:
        build = Path(temp)
        for name, content in files.items():
            (build / name).write_text(content, encoding="utf-8")
        base = [os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                str(tests / "task0043-panel-live.cpp")]
        for board in (1, 2):
            exe = build / f"panel-{board}"
            subprocess.run(base + [f"-DMOTHERBOARD={board}", "-o", str(exe)], check=True)
            subprocess.run([str(exe)], cwd=build, check=True, timeout=30)
        controls = (
            ("right-direction", "panel-writers.inc",
             "SenseOffsetControl::thresholdAfterPanelStep(digits, true)",
             "SenseOffsetControl::thresholdAfterPanelStep(digits, false)", "right must increase live P"),
            ("wrong-status-page", "panel-arrows.inc",
             "if (menuLevel == 0 && menuPos[0] == UiInfoPage::Adjustment) senseOffsetUpAction();",
             "if (menuLevel == 0 && menuPos[0] == UiInfoPage::Main) senseOffsetUpAction();",
             "right must increase live P"),
            ("printing-blocked", "panel-admission.inc",
             "void UIDisplay::executeAction(int action) {",
             "void UIDisplay::executeAction(int action) { if (Printer::printJob.isPrinting() && (action == UI_ACTION_RIGHT || action == UI_ACTION_BACK)) return;",
             "right must increase live P"),
            ("stop-edit", "panel-admission.inc",
             "if (Printer::printJob.externalChangesBlocked()) {", "if (false) {",
             "terminal or presentation must not edit P"),
            ("stored-render", "panel-fields.inc",
             "Printer::senseOffsetControl.limits().thresholdDigits",
             "Printer::senseOffsetControl.storedLimits().thresholdDigits", "LCD must show live P"),
        )
        for name, member, old, new, assertion in controls:
            path = build / member
            path.write_text(replace(files[member], old, new), encoding="utf-8")
            exe = build / name
            subprocess.run(base + ["-DMOTHERBOARD=1", "-o", str(exe)], check=True)
            result = subprocess.run([str(exe)], cwd=build, capture_output=True, text=True, timeout=30)
            assert result.returncode != 0 and assertion in result.stderr, (name, result.returncode, result.stderr)
            path.write_text(files[member], encoding="utf-8")
        print("Task0043 live panel: five independent dispatch/admission/render negatives PASS")


if __name__ == "__main__":
    main()
