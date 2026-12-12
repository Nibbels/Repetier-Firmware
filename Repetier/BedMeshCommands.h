// Private implementation fragment; included only by BedMesh.cpp.
#pragma once

namespace GCodeCommands {
namespace Calibration {

void selectBedMesh(GCode* cmd) {
    if (!cmd->hasOnlyMFields(GCodeFields::SField)) {
        showInvalidSyntax(cmd->M);
        return;
    }
    if (cmd->hasS()) {
        if (cmd->S != -1 && (cmd->S < 1 || cmd->S > BedMesh::maxSlots)) {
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

void adjustBedMesh(GCode* cmd) {
    if (!cmd->hasOnlyMFields(GCodeFields::SField | GCodeFields::ZField)
        || !cmd->hasZ() || cmd->Z != 0.0f
        || (cmd->hasS() && (cmd->S < 1 || cmd->S > BedMesh::maxSlots))) {
        showInvalidSyntax(cmd->M);
        return;
    }
    const uint8_t slot = cmd->hasS() ? uint8_t(cmd->S) : workingMesh.activeSlot();
    const bool saved = workingMesh.foldManualOffset(slot);
    Com::printFLN(saved ? PSTR("M3902: OK") : PSTR("M3902: ERROR"));
}

} // namespace Calibration
} // namespace GCodeCommands

