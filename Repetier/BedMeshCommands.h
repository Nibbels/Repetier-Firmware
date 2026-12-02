// Private implementation fragment; included only by BedMesh.cpp.
#ifndef BED_MESH_COMMANDS_H
#define BED_MESH_COMMANDS_H

namespace GCodeCommands {
namespace Calibration {

void disableBedCompensation() {
    queueTask(QueueTask::DisableZCompensation);
}

void enableBedCompensation() {
    if (!requireNoScan())
        return;
    if (Printer::zMotion.compensationEnabled()) {
        Com::printFLN(PSTR("Z compensation already on"));
        return;
    }

    if (!workingMesh.ensureAvailable()) {
        reportBedMeshField(PSTR("format "), workingMesh.format(), EEPROM_FORMAT, EEPROM_FORMAT);
        return;
    }

    if (!Printer::areAxisHomed()) {
        Com::printFLN(PSTR("Home axes before enabling Z compensation"));
        showError((void*)ui_text_z_compensation, (void*)ui_text_home_unknown);
        return;
    }

    queueTask(QueueTask::EnableZCompensation);

    // Wenn der nutzer im menü "autostart" gewählt hat, dann senseoffset sofort mit M3001 mitstarten.
    // Die Einstellwerte kommen dann aus dem EEPROM
    if (Printer::senseOffsetControl.autoStart())
        queueTask(QueueTask::EnableSenseOffset);
}

void selectBedMesh(GCode* pCommand) {
    long nTemp;
    if (Printer::zMotion.compensationEnabled()) {
        // do not allow to change the current heat bed z-compensation mesh while the z-compensation is active
        Com::printFLN(PSTR("Disable Z compensation before changing mesh"));
        showError((void*)ui_text_z_compensation, (void*)ui_text_operation_denied);
        return;
    }

    if (pCommand->hasS()) {
        nTemp = pCommand->S;

        if (nTemp < 1 || nTemp > EEPROM_MAX_HEAT_BED_SECTORS) {
            reportBedMeshSlot(nTemp);
            return;
        }

        if (workingMesh.activeSlot() != nTemp) {
            // we have to switch to another heat bed z-compensation mesh
            workingMesh.selectSlot((char)nTemp);
        }
    }

    Com::printFLN(PSTR("M3009: active bed mesh: "), int(workingMesh.activeSlot()));
}

void reportBedMesh(GCode* pCommand) {
    long nTemp;
    char format;
    char nOldHeatBed = 127;

    if (pCommand->hasS()) {
        nTemp = pCommand->S;
    } else {
        // we output the current z-compensation mesh in case no other z-compensation mesh is specified
        nTemp = workingMesh.activeSlot();
    }

    if (pCommand->hasP()) {
        format = pCommand->P ? 1 : 0;
    } else {
        format = 0;
    }

    if (nTemp < 1 || nTemp > EEPROM_MAX_HEAT_BED_SECTORS) {
        reportBedMeshSlot(nTemp);
        return;
    }

    if (workingMesh.activeSlot() != nTemp) {
        // remember current z-compensation mesh
        nOldHeatBed = workingMesh.activeSlot();
        // we have to switch to another z-compensation mesh
        if (!workingMesh.selectSlot((char)nTemp))
            return;
    }

    if (workingMesh.ensureAvailable()) {
        Com::printFLN(PSTR("M3013: active bed mesh: "));
        workingMesh.report(format);
    } else {
        reportBedMeshField(PSTR("format "), workingMesh.format(), EEPROM_FORMAT, EEPROM_FORMAT);
        showError((void*)ui_text_z_compensation, (void*)ui_text_invalid_mesh);
    }

    if (nOldHeatBed != 127) {
        // restore z-compensation mesh, in case we switched them
        workingMesh.selectSlot(nOldHeatBed);
    }
}

void adjustBedMesh(GCode* pCommand) {
    if (!requireNoScan())
        return;
    if (pCommand->hasR())
        workingMesh.repairDeepestHole();
    if (pCommand->hasE())
        workingMesh.flatten();

    if (pCommand->hasZ()) {
        if (!workingMesh.ensureAvailable()) {
            Com::printFLN(PSTR("Run a bed scan first"));
            return;
        }

        float offsetMm = (float)pCommand->Z;
        if (offsetMm > 0.2f)
            offsetMm = 0.2f;
        if (offsetMm < -0.2f)
            offsetMm = -0.2f;

        const bool transfer = offsetMm == 0.0f;
        Com::printFLN(PSTR("-Z raises bed, +Z lowers bed"));
        if (transfer)
            Com::printFLN(PSTR("Z0 folds offset into bed mesh, same gap"));

        workingMesh.updateExtents();
        Com::printFLN(PSTR("Old min gap [steps] "), -workingMesh.highestZSteps());

        const float stepsPerMm = Printer::stepsPerMm(Z_AXIS);
        const long deltaZ = transfer ? Printer::zOffset.manualSteps(stepsPerMm)
                                     : long(offsetMm * stepsPerMm);
        Com::printFLN(PSTR("Shift [mm] "), offsetMm);
        Com::printFLN(PSTR("Shift [steps] "), deltaZ);

        long newTop = 0;
        switch (workingMesh.shiftWorking(deltaZ, stepsPerMm, transfer, newTop)) {
        case WorkingBedMesh::ShiftResult::Overflow:
            printBedMeshMessage(PSTR("shift out of range"));
            return;
        case WorkingBedMesh::ShiftResult::Collision:
            Com::printF(PSTR("Collision risk at "), int(newTop));
            Com::printFLN(PSTR(" steps / "), Printer::mmPerStep(Z_AXIS) * float(newTop), 2);
            return;
        case WorkingBedMesh::ShiftResult::Applied:
            break;
        }

        if (newTop > 0)
            Com::printFLN(PSTR("Bed mesh above Z0, check Z-screw"));
        Com::printFLN(PSTR("New min gap [steps] "), -newTop);
        Com::printFLN(PSTR("New min gap [mm] "), -Printer::mmPerStep(Z_AXIS) * float(newTop), 2);
    }

    if (pCommand->hasS()) {
        const char* status = PSTR("ERROR invalid slot/mesh");
        if (pCommand->S >= 1 && pCommand->S <= EEPROM_MAX_HEAT_BED_SECTORS) {
            status = workingMesh.saveSlot(static_cast<uint8_t>(pCommand->S)) ? PSTR("OK") : PSTR("ERROR");
        }
        Com::printF(PSTR("M3902: Save "));
        Com::printFLN(status);
    }
}

} // namespace Calibration
} // namespace GCodeCommands

#endif // BED_MESH_COMMANDS_H
