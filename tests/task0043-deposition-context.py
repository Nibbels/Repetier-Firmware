"""Private actual-source preflight of profile/multiplier/flow context owners.

Reuses the tested preset fence. Actual StartLine setup/restore surrounds a
supplied queueLines body. No shipping hooks, physical motion or ADC proof.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def fragments(tests, fw):
    shared = runpy.run_path(str(tests / 'task0043-preset-writers.py'))
    replace, section = shared['replace'], shared['section']
    def read(name):
        return (fw / name).read_text(encoding='utf-8')
    header = shared['candidate'](read('SenseOffsetControl.h'))
    header = replace(header, '    bool beginPreset() {',
        '    void revokeContextLocked() { assert(!interruptsEnabled); revokePresetLocked(); }\n\n    bool beginPreset() {')
    # Profile publication is a single foreground owner. Do not revoke on
    # rejected geometry or ordinary live SenseOffset increments.
    profile = section(read('BedMeshStorage.h'), 'bool WorkingBedMesh::publishProfile(', '\nbool WorkingBedMesh::loadSector(')
    profile = replace(profile, '    publishVerifiedGeometry(profile.header.slot);',
        '    publishVerifiedGeometry(profile.header.slot);\n    revokeContext();')
    printer = read('Printer.h')
    multipliers = section(printer, '    static int feedrateMultiplier()', '\n    static ZOffset zOffset;')
    # Use exact existing clamped publication via Commands, not hot-path
    # rate arithmetic. A no-op admitted value leaves recognition intact.
    commands = section(read('Commands.cpp'), 'void Commands::changeFeedrateMultiply(', '\nvoid Commands::setFanSpeed(')
    commands = replace(commands, '    Printer::setFeedrateMultiplier(admitted);',
        '    if (admitted != Printer::feedrateMultiplier()) revokeContext();\n    Printer::setFeedrateMultiplier(admitted);')
    commands = replace(commands, '    Printer::setFlowMultiplier(admitted / 100.0f);',
        '    if (admitted / 100.0f != Printer::flowMultiplier()) revokeContext();\n    Printer::setFlowMultiplier(admitted / 100.0f);')
    # Pin the actual menu filtering contract rather than inventing masks.
    menus = read('UiMenu.h')
    # CU068 retired the panel E-origin command. The existing independent
    # ui-retired-actions.py owns absence across ALL maintained scopes;
    # duplicating its forbidden identifiers here would itself violate it.
    # Host G92 still owns its E-coordinate path; the actual StartLine
    # logical E snapshot/restore and all existing event assertions remain.
    assert read('GCodeCommands.cpp').count('case 92: setLogicalPosition(com);') == 1
    logical = section(read('GCodeMotion.cpp'), 'void setLogicalPosition(', '\nvoid selectAbsoluteExtrusion(')
    assert logical.count('Printer::setEPositionMM(com->E);') == 1
    digit_entry = 'UI_MENU_ACTIONCOMMAND_FILTER(ui_menu_digits_cmp,UI_TEXT_DO_DIGIT_COMPENSATION,UI_ACTION_DIGIT_COMPENSATION,0, MENU_MODE_PRINTING | MENU_MODE_PAUSED)'
    busy_entry = digit_entry.replace('MENU_MODE_PRINTING | MENU_MODE_PAUSED', 'MENU_MODE_BUSY')
    assert menus.count(digit_entry) + menus.count(busy_entry) == 1, 'review Digit-CMP menu owner'
    if busy_entry in menus:
        digit_entry = busy_entry
    entry = section(read('Ui.cpp'), 'bool UIMenuEntry::showEntry() const {', '} // showEntry') + '}\n'
    assert entry.count('uid.menuHomingActive()') == int(digit_entry == busy_entry), 'review derived homing menu state'
    ui = read('UiSettings.cpp')
    edits = section(ui, '    case UI_ACTION_FEEDRATE_MULTIPLY:', '    case UI_ACTION_MOTOR_IDLE:')
    profileEdits = section(ui, '    case UI_ACTION_FLOW_MIN:', '    case UI_ACTION_MICROSTEPS_XY:')
    assert profileEdits.count('Printer::digitCompensation.setFlowProfile(profile);') == 4
    profileEdits = profileEdits.replace('Printer::digitCompensation.setFlowProfile(profile);', 'externalFlowEdit(profile);')
    prime = read('StartLine.cpp')
    # Keep real settings parsing and the full admission/snapshot/cleanup
    # owner. Only queueLines is a supplied event body in this experiment.
    prefix = section(prime, 'namespace {\nstruct Settings {', '\n// Absolute machine millimetres')
    suffix = prime[prime.index('struct ExtrusionState {'):]
    suffix = replace(suffix, '        phase_ = Phase::Running;', '        phase_ = Phase::Running;\n        beginRecognition(command);')
    suffix = replace(suffix, '        phase_ = Phase::Idle;', '        finishRecognition(settled,skipRequested());\n        phase_ = Phase::Idle;')
    wait = '    const bool settled = Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume);'
    suffix = replace(suffix, wait, wait + '\n    prepareRecognition();\n    lateExternalEdit();')
    return {
        'SenseOffsetControl.h': header,
        'profile.inc': profile,
        'reference.inc': read('BedMeshGrid.h')[read('BedMeshGrid.h').index('bool WorkingBedMesh::referenceFits('):],
        'multipliers.inc': multipliers,
        'eposition.inc': section(printer, '    static INLINE void setEPositionMM(', '\n    static INLINE void stopDirectAxis('),
        'command.inc': commands,
        'ui-edits.inc': edits + profileEdits,
        'prime.inc': 'StartLine Printer::startLine;\n' + prefix + '\nvoid queueLines(const Settings& settings) { externalEdit(settings.flow); }\n' + suffix,
        # Instantiate the real selected menu entry instead of restating its mask.
        'digit-menu.inc': '#define UI_MENU_ACTIONCOMMAND_FILTER(id,text,action,filter,nofilter) static const UIMenuEntry id{filter,nofilter};\n'
                          + digit_entry + '\n#undef UI_MENU_ACTIONCOMMAND_FILTER\n',
        'mode.inc': section(printer, '    static INLINE uint8_t activeMenuModes()', '\n    static INLINE bool isMenuMode('),
        'entry.inc': entry,
        'jog.inc': section(read('PanelMotion.cpp'), 'bool Printer::canStartPanelJog()', '\nbool Printer::startPanelJog('),
    }


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / 'Repetier'
    with TemporaryDirectory(prefix='rfx0043-deposition-context-') as tmp:
        build = Path(tmp)
        for name, content in fragments(tests, fw).items():
            (build / name).write_text(content, encoding='utf-8')
        exe = build / 'owners'
        subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=all', '-I', str(build), '-I', str(fw), str(tests / 'task0043-deposition-context.cpp'), '-o', str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == '__main__':
    main()
