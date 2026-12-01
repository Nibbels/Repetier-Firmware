// Private implementation fragment; included only by BedMatrix.cpp.
#ifndef BED_MATRIX_COMMANDS_H
#define BED_MATRIX_COMMANDS_H

namespace GCodeCommands {
namespace Calibration {

void disableBedCompensation() {
    queueTask(QueueTask::DisableZCompensation);
}

void enableBedCompensation() {
    if (isAnyScanRunning()) {
        Com::printFLN(PSTR("M3001: z-CMP unavailable during scan"));
        return;
    }
    if (Printer::doHeatBedZCompensation) {
        Com::printFLN(PSTR("M3001: z-CMP already on"));
        return;
    }

    if (g_ZCompensationMatrix[0][0] != EEPROM_FORMAT) {
        // we try to load the z compensation matrix before its first usage because this can take some time
        prepareZCompensation();
    }

    if (g_ZCompensationMatrix[0][0] != EEPROM_FORMAT) {
        Com::printF(PSTR("M3001: invalid bed matrix ( "), g_ZCompensationMatrix[0][0]);
        Com::printF(PSTR(" / "), EEPROM_FORMAT);
        Com::printFLN(PSTR(" )"));
        return;
    }

    if (!Printer::areAxisHomed()) {
        Com::printFLN(PSTR("M3001: home axes before z-CMP"));
        showError((void*)ui_text_z_compensation, (void*)ui_text_home_unknown);
        return;
    }

    queueTask(QueueTask::EnableZCompensation);

    // Wenn der nutzer im menü "autostart" gewählt hat, dann senseoffset sofort mit M3001 mitstarten.
    // Die Einstellwerte kommen dann aus dem EEPROM
    if (Printer::senseOffsetControl.autoStart())
        queueTask(QueueTask::EnableSenseOffset);
}

void selectBedMatrix(GCode* pCommand) {
    long nTemp;
    if (Printer::doHeatBedZCompensation) {
        // do not allow to change the current heat bed z-compensation matrix while the z-compensation is active
        {
            Com::printFLN(PSTR("M3009: disable z-CMP before changing matrix"));
        }

        showError((void*)ui_text_z_compensation, (void*)ui_text_operation_denied);
        return;
    }

    if (pCommand->hasS()) {
        nTemp = pCommand->S;

        if (nTemp < 1 || nTemp > EEPROM_MAX_HEAT_BED_SECTORS) {
            {
                Com::printF(PSTR("M3009: invalid heat bed z matrix ("), nTemp);
                Com::printFLN(PSTR(")"));
            }
            return;
        }

        if (g_nActiveHeatBed != nTemp) {
            // we have to switch to another heat bed z-compensation matrix
            switchActiveHeatBed((char)nTemp);
        }
    }

    Com::printFLN(PSTR("M3009: active bed matrix: "), g_nActiveHeatBed);
}

void reportBedMatrix(GCode* pCommand) {
    long nTemp;
    char format;
    char nOldHeatBed = 127;

    if (pCommand->hasS()) {
        nTemp = pCommand->S;
    } else {
        // we output the current z-compensation matrix in case no other z-compensation matrix is specified
        nTemp = g_nActiveHeatBed;
    }

    if (pCommand->hasP()) {
        format = pCommand->P ? 1 : 0;
    } else {
        format = 0;
    }

    if (nTemp < 1 || nTemp > EEPROM_MAX_HEAT_BED_SECTORS) {
        {
            Com::printF(PSTR("M3013: invalid heat bed z matrix ("), nTemp);
            Com::printFLN(PSTR(")"));
        }
        return;
    }

    if (g_nActiveHeatBed != nTemp) {
        // remember current z-compensation matrix
        nOldHeatBed = g_nActiveHeatBed;
        // we have to switch to another z-compensation matrix
        if (!switchActiveHeatBed((char)nTemp))
            return;
    }

    if (g_ZCompensationMatrix[0][0] != EEPROM_FORMAT) {
        // we load the z-compensation matrix before its first usage because this can take some time
        prepareZCompensation();
    }

    if (g_ZCompensationMatrix[0][0] == EEPROM_FORMAT) {
        Com::printFLN(PSTR("M3013: active bed matrix: "));
        outputCompensationMatrix(format);
    } else {
        {
            Com::printF(PSTR("M3013: invalid bed matrix ( "), g_ZCompensationMatrix[0][0]);
            Com::printF(PSTR(" / "), EEPROM_FORMAT);
            Com::printFLN(PSTR(" )"));
        }

        showError((void*)ui_text_z_compensation, (void*)ui_text_invalid_matrix);
    }

    if (nOldHeatBed != 127) {
        // restore z-compensation matrix, in case we switched them
        switchActiveHeatBed(nOldHeatBed);
    }
}

void adjustBedMatrix(GCode* pCommand) {
    if (isAnyScanRunning()) {
        Com::printFLN(PSTR("M3902: scan active"));
        return;
    }
    // NMM Funktion 1 - R=Repair
    if (pCommand->hasR()) {
        // Search for a hole within the heat beds z-Matrix
        fixKeramikLochInMatrix();
    }

    if (pCommand->hasE()) {
        // Completly wipe the matrix-data to zero->flatten the matrix to nothing.
        setMatrixNull();
    }
    // NMM Funktion 2 - Z=Offset manuell nachstellen
    if (pCommand->hasZ()) {
        if (g_ZCompensationMatrix[0][0] != EEPROM_FORMAT) {
            // we load the z compensation matrix before its first usage because this can take some time
            Com::printFLN(PSTR("M3902: loading matrix"));
            prepareZCompensation();
        }
        if (g_ZCompensationMatrix[0][0] == EEPROM_FORMAT) {
            // Search for a hole within the heat beds z-Matrix
            float hochrunter = (float)pCommand->Z;
            if (hochrunter > 0.2f)
                hochrunter = 0.2f;
            if (hochrunter < -0.2f)
                hochrunter = -0.2f;

            Com::printSharpLine();

            Com::printFLN(PSTR("M3902: -Z bed up (gap smaller); +Z down."));
            if (hochrunter == 0.0f)
                Com::printFLN(PSTR("M3902: Z=0: same gap; merge/reset offset."));

            Com::printSharpLine();

            // determine the minimal distance between extruder and heat bed
            determineCompensationOffsetZ(); // -> schreibt kleinsten abstand in g_offsetZCompensationSteps, sollte schon drin sein, aber man weiß nie.
            Com::printFLN(PSTR("M3902: old min gap [steps]="), -1 * (int)g_offsetZCompensationSteps);

            const bool transfer = hochrunter == 0.0f;
            const float stepsPerMm = Printer::stepsPerMm(Z_AXIS);
            const long deltaZ = transfer ? Printer::zOffset.manualSteps(stepsPerMm)
                                         : long(hochrunter * stepsPerMm);

            Com::printFLN(PSTR("M3902: Delta Z [mm]="), hochrunter);
            Com::printFLN(PSTR("M3902: Delta Z [Steps]="), deltaZ);

            // A uniform shift preserves the order of the matrix extrema.
            if (deltaZ < INT16_MIN - long(g_ZCompensationMax) ||
                deltaZ >= INT16_MAX - g_offsetZCompensationSteps) {
                Com::printFLN(PSTR("M3902: ERROR overflow"));
                return;
            }
            const long newTop = g_offsetZCompensationSteps + deltaZ;
            const auto& probe = ::Calibration::probeSettings();
            if (newTop > long(stepsPerMm * probe.startLiftMm) + probe.fastApproachSteps) {
                Com::printF(PSTR("M3902: ERROR collision, positive matrix: "), int(newTop));
                Com::printFLN(PSTR(" steps / "), Printer::mmPerStep(Z_AXIS) * float(newTop), 2);
                Com::printFLN(PSTR(" [mm]"));
                return;
            }

            for (uint8_t x = 1; x <= g_uZMatrixMax[X_AXIS]; ++x)
                for (uint8_t y = 1; y <= g_uZMatrixMax[Y_AXIS]; ++y)
                    g_ZCompensationMatrix[x][y] = short(g_ZCompensationMatrix[x][y] + deltaZ);

            g_offsetZCompensationSteps = newTop;
            g_ZCompensationMax = short(g_ZCompensationMax + deltaZ);
            if (transfer)
                Printer::zOffset.beginMatrixTransfer(stepsPerMm);
            g_ZMatrixChangedInRam = 1;

            if (newTop > 0)
                Com::printFLN(PSTR("M3902: WARNING positive matrix; Z-screw!"));
            Com::printFLN(PSTR("M3902: new min gap [steps]="), -1 * (int)g_offsetZCompensationSteps);
            Com::printFLN(PSTR("M3902: new min gap [mm]="), -1 * Printer::mmPerStep(Z_AXIS) * (float)g_offsetZCompensationSteps, 2);
        } else {
            Com::printFLN(PSTR("M3902: ERROR matrix unavailable; run bed scan"));
            return;
        }
    }

    // NMM Funktion 3 - S=Save,Sichern der Matrix an spezielle EEPROM-Position
    if (pCommand->hasS()) {
        if (pCommand->S >= 1 && pCommand->S <= EEPROM_MAX_HEAT_BED_SECTORS) {
            // save the determined values to the EEPROM @ savepoint "pCommand->S" Standard: 1..9
            unsigned int savepoint = (unsigned int)pCommand->S;
            if (saveCompensationMatrix((unsigned int)(EEPROM_SECTOR_SIZE * savepoint)))
                Com::printFLN(PSTR("M3902: Save OK"));
            else
                Com::printFLN(PSTR("M3902: Save ERROR"));
        } else {
            Com::printFLN(PSTR("M3902: Save ERROR invalid slot/matrix"));
        }
    }
}

} // namespace Calibration
} // namespace GCodeCommands

#endif // BED_MATRIX_COMMANDS_H
