// Private implementation fragment; included only by BedMesh.cpp.
#ifndef BED_MESH_COMMANDS_H
#define BED_MESH_COMMANDS_H

namespace GCodeCommands {
namespace Calibration {

void selectBedMesh(GCode* cmd) {
    if (!cmd->hasOnlyMFields(GCode::SField)) {
        showInvalidSyntax(cmd->M);
        return;
    }
    if (cmd->hasS()) {
        if (cmd->S != -1 && (cmd->S < 1 || cmd->S > EEPROM_MAX_HEAT_BED_SECTORS)) {
            showInvalidSyntax(cmd->M);
            return;
        }
        if (!workingMesh.selectSlot(cmd->S == -1 ? 0 : uint8_t(cmd->S))) {
            printBedMeshMessage(PSTR("selection failed"));
            return;
        }
    }
    // -1 is the public Off value. Zero is never a selectable storage sector.
    Com::printFLN(PSTR("M3009: mesh "), workingMesh.activeSlot() ? int(workingMesh.activeSlot()) : -1);
}

void reportBedMesh(GCode* cmd) {
    if (!cmd->hasOnlyMFields(GCode::SField | GCode::PField)
        || (cmd->hasP() && cmd->P != 0 && cmd->P != 1)
        || (cmd->hasS() && (cmd->S < 1 || cmd->S > EEPROM_MAX_HEAT_BED_SECTORS))) {
        showInvalidSyntax(cmd->M);
        return;
    }
    // Serial output and a foreign-sector dump can each hold the foreground
    // for seconds. Drain all motion/Advance first, including during a print.
    // Exclude panel G28 and other actions while this caller owns the drain.
    UIDisplay::ScopedActionExclusion panelExclusion(uid);
    if (!requireNoScan() || !Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Cancel)
        || !requireNoScan())
        return;
    if (!workingMesh.reportSlot(cmd->hasS() ? uint8_t(cmd->S) : workingMesh.activeSlot(), cmd->hasP() && cmd->P))
        printBedMeshMessage(PSTR("unavailable"));
}

void adjustBedMesh(GCode* cmd) {
    if (!cmd->hasOnlyMFields(GCode::SField | GCode::ZField)
        || !cmd->hasZ() || cmd->Z != 0.0f
        || (cmd->hasS() && (cmd->S < 1 || cmd->S > EEPROM_MAX_HEAT_BED_SECTORS))) {
        showInvalidSyntax(cmd->M);
        return;
    }
    const uint8_t slot = cmd->hasS() ? uint8_t(cmd->S) : workingMesh.activeSlot();
    const bool saved = workingMesh.foldManualOffset(slot);
    Com::printFLN(saved ? PSTR("M3902: OK") : PSTR("M3902: ERROR"));
}

} // namespace Calibration
} // namespace GCodeCommands

#endif // BED_MESH_COMMANDS_H
