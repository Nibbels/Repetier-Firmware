/*
    This file is part of the Repetier-Firmware for RF devices from Conrad Electronic SE.

    Repetier-Firmware is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    Repetier-Firmware is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with Repetier-Firmware.  If not, see <http://www.gnu.org/licenses/>.
*/

// Motion and extrusion G-code handlers; planning and pulse execution are delegated to motion owners.

#include "Repetier.h"
#include "GCodeCommands.h"
#include "MotionPlanner.h"
#include "MotionNumericDomain.h"

// XYZ resolutions admit the full clamp range. E has no such clamp, so check
// its scaled value too before publishing any axis and rebuilding derived limits.
void Printer::setAccelerationFromGCode(GCode* com) {
    const bool printing = com->M == 201;
    if ((com->hasX() && !MotionNumericDomain::finite(com->X)) ||
        (com->hasY() && !MotionNumericDomain::finite(com->Y)) ||
        (com->hasZ() && !MotionNumericDomain::finite(com->Z)) ||
        (com->hasE() && !MotionNumericDomain::acceleration(com->E, stepsPerMm(E_AXIS)))) {
        Com::printErrorFLN(printing ? PSTR("M201: invalid acceleration") : PSTR("M202: invalid acceleration"));
        return;
    }
    const float* const fields[] = {com->hasX() ? &com->X : nullptr,
                                   com->hasY() ? &com->Y : nullptr,
                                   com->hasZ() ? &com->Z : nullptr};
    float* limits = printing ? maxAccelerationMMPerSquareSecond_ : maxTravelAccelerationMMPerSquareSecond_;
    for (uint8_t axis = X_AXIS; axis <= Z_AXIS; ++axis) {
        if (fields[axis]) {
            const float lo = axis == Z_AXIS ? ACCELERATION_MIN_Z : ACCELERATION_MIN_XY;
            const float hi = axis == Z_AXIS ? ACCELERATION_MAX_Z : ACCELERATION_MAX_XY;
            limits[axis] = RMath::clamp(*fields[axis], lo, hi);
        }
    }
    if (com->hasE())
        limits[E_AXIS] = com->E;
    updateDerivedParameter();
}

namespace GCodeCommands {

void queueLinearMove(GCode* com) {
    if (isMovingAllowed(PSTR("G0/1")) && Printer::queueGCodeCoordinates(com))
        Printer::inactivity.recordActivity(HAL::timeInMilliseconds());
}

void dwellMilliseconds(uint32_t duration) {
    if (!Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume))
        return;
    MachineInactivity::WaitOwner activity(Printer::inactivity);
    if (duration) activity.admit();
    const uint32_t started = HAL::timeInMilliseconds();

    // Preserve the inclusive final clock tick (also for G4 without P/S).
    // Elapsed unsigned time is independent of the clock wrapping at zero.
    while (uint32_t(HAL::timeInMilliseconds() - started) <= duration) {
        Commands::checkForPeriodicalActions(Processing);
        if (Printer::printJob.emergencyLocked()) return;
    }
}

void dwell(GCode* com) {
    // The former deadline comparison admitted durations below 2000000000 ms.
    // Keep that domain, including S overriding P, and reject before conversion.
    constexpr int32_t maxDurationMs = 1999999999L;
    const bool seconds = com->hasS();
    const int32_t value = seconds ? com->S : (com->hasP() ? com->P : 0);
    if (value < 0 || value > (seconds ? maxDurationMs / 1000 : maxDurationMs)) {
        Com::printErrorFLN(PSTR("G4: invalid dwell duration"));
        return;
    }
    const uint32_t duration = seconds ? uint32_t(value) * 1000UL : uint32_t(value);
    dwellMilliseconds(duration);
}

void homeAxes(GCode* com) {
    if (!isHomingAllowed()) {
        return;
    }
    uint8_t home_all_axis = (com->hasNoXYZ() && !com->hasE());
    if (com->hasE()) {
        Printer::setEPositionMM(0); // G92 E0
    }
    if (home_all_axis || !com->hasNoXYZ())
        Printer::homeAxesAndEnableCompensation(home_all_axis || com->hasX(),
                                              home_all_axis || com->hasY(),
                                              home_all_axis || com->hasZ());
}

void selectAbsolutePositioningWithSource(bool internal) {
    Printer::gcodeModes.setRelativeXYZ(false);
    if (internal)
        Com::printInfoFLN(PSTR("Absolute positioning"));
}

void selectAbsolutePositioning(GCode* com) {
    selectAbsolutePositioningWithSource(com->internalCommand);
}

void selectRelativePositioning(GCode* com) {
    Printer::gcodeModes.setRelativeXYZ(true);
    if (com->internalCommand)
        Com::printInfoFLN(PSTR("Relative positioning"));
}

static bool scanOwnsCoordinates() {
    if (!isAnyScanRunning()) return false;
    Com::printErrorFLN(ui_text_operation_denied);
    return true;
}

void setLogicalPosition(GCode* com) {
    if (scanOwnsCoordinates()) return;
    // Reject the whole coordinate transaction before changing any offset.
    if (com->hasE() && !MotionNumericDomain::finite(com->E)) {
        Com::printErrorFLN(PSTR("G92: invalid position"));
        return;
    }
    if (!com->hasNoXYZ()) {
        // set the origin only in case we got any x, y and/or z offset
        float xOff = Printer::moveTarget.workOffsetMM(X_AXIS);
        float yOff = Printer::moveTarget.workOffsetMM(Y_AXIS);
        float zOff = Printer::moveTarget.workOffsetMM(Z_AXIS);

        if (com->hasX())
            xOff = com->X - Printer::moveTarget.machineMM(X_AXIS);
        if (com->hasY())
            yOff = com->Y - Printer::moveTarget.machineMM(Y_AXIS);
        if (com->hasZ())
            zOff = com->Z - Printer::moveTarget.machineMM(Z_AXIS);

        if (!MotionNumericDomain::finite(xOff) || !MotionNumericDomain::finite(yOff) ||
            !MotionNumericDomain::finite(zOff)) {
            Com::printErrorFLN(PSTR("G92: invalid position"));
            return;
        }
        Printer::setOrigin(xOff, yOff, zOff);
    }
    if (com->hasE()) {
        Printer::setEPositionMM(com->E);
    }
}

void selectAbsoluteExtrusion() {
    Printer::gcodeModes.setRelativeEOverride(false);
}

void selectRelativeExtrusion() {
    Printer::gcodeModes.setRelativeEOverride(true);
}

void configureStepperShutdown(GCode* com) {
    if (scanOwnsCoordinates()) return;
    if (!com->hasOnlyMFields(GCodeFields::SField)) {
        showInvalidSyntax(com->M);
        return;
    }
    const auto admitted = [] {
        return !Printer::blockAll && !Printer::printJob.commandsBlocked()
            && !Printer::printJob.completionActive() && !Printer::pause.blocksCalibration();
    };
    if (!admitted()) return;
    if (com->hasS()) {
        if (!Printer::inactivity.setStepperTimeoutSeconds(com->S))
            showInvalidSyntax(com->M);
    } else {
        if (Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Resume)
            && !scanOwnsCoordinates() && admitted())
            Printer::disableAllSteppersNow();
    }
}

void setFeedrateMultiplier(GCode* com) {
    Commands::changeFeedrateMultiply(com->getS(100));
}

void setFlowMultiplier(GCode* com) {
    Commands::changeFlowrateMultiply(com->getS(100));
}

void configureAdvance(GCode* com) {
    // Keep transient fine tuning below 20 ms, but reject values outside
    // the supported nonnegative lead-time range (including NaN/Inf).
    if (com->hasY() && !(com->Y >= 0.0f && com->Y <= 250.0f)) {
        Com::printErrorFLN(PSTR("M233: Advance Y must be 0..250 ms"));
    } else if (com->hasY() && com->Y != Extruder::current->advanceL && Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Resume)) {
        Extruder::current->advanceL = com->Y;
        Printer::applyAdvanceSettings();
    }
    Com::printF(Com::tLinearLColon, Extruder::current->advanceL);
    Com::println();
}

void finishMotion() {
    Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Resume);
}

void setManualZOffset(GCode* pCommand) {
    if (scanOwnsCoordinates()) return;
    long nTemp;
    // S in micrometers, Z in millimeters
    const bool inMillimeters = pCommand->hasZ();
    if (inMillimeters) {
        constexpr float maxOffsetMm = ZOffset::maxManualMicrometers / 1000.0f;
        if (!isfinite(pCommand->Z)) {
            showInvalidSyntax(pCommand->M);
            return;
        }
        pCommand->Z = RMath::clamp(pCommand->Z, -maxOffsetMm, maxOffsetMm);
        nTemp = long(pCommand->Z * 1000);
    } else if (pCommand->hasS()) {
        nTemp = RMath::clamp(pCommand->S, -ZOffset::maxManualMicrometers, ZOffset::maxManualMicrometers);
    } else {
        showInvalidSyntax(pCommand->M);
        return;
    }

    if (!BedMesh::setManualOffset(nTemp))
        Com::printErrorFLN(PSTR("Z-offset edit rejected"));
}

void testHomingRepeatability(GCode* pCommand) {
    // Suspend the automatic correction for this guarded physical diagnostic.
    if (!isHomingAllowed())
        return;
    if (Printer::blockAll || !Printer::printJob.isIdle() || Printer::pause.blocksCalibration() ||
        PrintLine::hasLines() || PrintLine::directMoveActive()) {
        Com::printErrorFLN(PSTR("M3028 requires idle motion"));
        return;
    }
    if (pCommand->hasNoXYZ()) return;
    Printer::disableCMPnow(true);
    if (Printer::zMotion.correctionCleared()) {
        if (pCommand->hasX()) Printer::checkHome(X_AXIS);
        if (pCommand->hasY()) Printer::checkHome(Y_AXIS);
        if (pCommand->hasZ()) Printer::checkHome(Z_AXIS);
    } else {
        Com::printErrorFLN(PSTR("M3028: Z correction blocked"));
    }
    Printer::enableCMPnow();
}

void requestPrintPause(GCode* pCommand) {
    const bool park = pCommand->hasS() && pCommand->S >= 2 && Printer::areAxisHomed();
    Printer::pause.queueRequest(park ? PrintPause::Destination::Park : PrintPause::Destination::InPlace);
}

void setPauseParkingOffsets(GCode* pCommand) {
    if (pCommand->hasNoXYZ() && !pCommand->hasE()) {
        showInvalidSyntax(pCommand->M);
        return;
    }
    // Read only supplied parameters. The owner admits the whole command
    // before diagnostics can pump services; absent values remain untouched.
    float target[4];
    uint8_t mask = 0;
    for (uint8_t axis = 0; axis < 4; ++axis) {
        switch (axis) {
        case X_AXIS: if (!pCommand->hasX()) continue; target[axis] = pCommand->X; break;
        case Y_AXIS: if (!pCommand->hasY()) continue; target[axis] = pCommand->Y; break;
        case Z_AXIS: if (!pCommand->hasZ()) continue; target[axis] = pCommand->Z; break;
        default: if (!pCommand->hasE()) continue; target[axis] = pCommand->E; break;
        }
        mask |= 1U << axis;
    }
    if (!Printer::pause.configureParking(target, mask)) {
        Com::printErrorFLN(PSTR("M3105: invalid pause offset"));
        return;
    }
    for (uint8_t axis = 0; axis < 4; ++axis) {
        if (!(mask & (1U << axis))) continue;
        Com::printF(PSTR("M3105: new "));
        if (axis == E_AXIS)
            Com::printF(PSTR("extruder pause offset: "), target[axis], 4);
        else {
            Com::print(char('x' + axis));
            Com::printF(PSTR(" pause offset: "), target[axis], 4);
        }
        Com::printFLN(PSTR(" [mm]"));
    }
}

void setEmergencyPauseDigits(GCode* pCommand) {
    const auto limits = Printer::pressureProtection.pauseLimits();
    long nMin = limits.minimum;
    long nMax = limits.maximum;

    if (pCommand->hasS()) {
        // test and take over the specified value - this is our new min value
        nMin = pCommand->S;
    }
    if (pCommand->hasP()) {
        // test and take over the specified value - this is our new max value
        nMax = pCommand->P;
    }

    if (nMin < EMERGENCY_PAUSE_DIGITS_MIN)
        nMin = EMERGENCY_PAUSE_DIGITS_MIN;
    if (nMax > EMERGENCY_PAUSE_DIGITS_MAX)
        nMax = EMERGENCY_PAUSE_DIGITS_MAX;

    const bool disable = nMin == 0 && nMax == 0;
    if (disable || nMin < nMax) {
        Printer::pressureProtection.setPauseLimits({int16_t(nMin), int16_t(nMax)});
    } else {
        Com::printErrorFLN(PSTR("M3075: invalid pause band"));
    }
}

void setSenseOffsetParameters(GCode* pCommand) {
    auto& controller = Printer::senseOffsetControl;
    const auto stored = controller.storedLimits();
    int16_t digits = stored.thresholdDigits, maximum = stored.maxMicrometers;
    bool saveDigits = false, saveMaximum = false;
    bool error = false;
    // Statusänderung P10000 ([digits])
    if (pCommand->hasP()) {
        if (pCommand->P > 32767)
            pCommand->P = 32767;
        if (pCommand->P >= 0 && pCommand->P < EMERGENCY_PAUSE_DIGITS_MAX) {
            if (pCommand->P) {
                Com::printFLN(PSTR("M3909 P [digits]: "), pCommand->P);
                digits = int16_t(pCommand->P);
                saveDigits = true;
            } else {
                controller.setThresholdDigits(0);
                error = true;
            }
        } else {
            Com::printFLN(PSTR("M3909: invalid P threshold"));
            error = true;
        }
    }

    if (pCommand->hasS()) {
        if (pCommand->S > 0 && pCommand->S <= 300) {
            const int16_t maxMicrometers = pCommand->S;
            controller.setMaxMicrometers(maxMicrometers);
            Com::printFLN(PSTR("M3909 S:"), maxMicrometers);
            maximum = maxMicrometers;
            saveMaximum = true;
        } else {
            Com::printFLN(PSTR("M3909: S outside 1..300 um; calibrate first"));
            error = true;
        }
    }

    if (saveDigits || saveMaximum)
        EEPROM::storeSenseOffsetSettings(digits, maximum, saveDigits, saveMaximum);
    if (Printer::printJob.emergencyLocked()) return;

    // Statusausgabe per M3909
    const auto limits = controller.limits();
    if (limits.thresholdDigits) {
        Com::printF(PSTR("M3909 P:+-"), limits.thresholdDigits);
        Com::printF(PSTR(" digits S:"), limits.maxMicrometers);
        Com::printFLN(PSTR(" um"));
    } else {
        Com::printFLN(Com::tSenseOffsetDisabled);
    }

    if (!error)
        queueTask(QueueTask::EnableSenseOffset);
}

void setDigitFlowParameters(GCode* pCommand) {
    auto profile = Printer::digitCompensation.flowProfile();
    if (pCommand->hasS() && pCommand->hasP()) {
        short min = RMath::absolute(static_cast<short>(pCommand->S));
        short max = RMath::absolute(static_cast<short>(pCommand->P));
        if (min > max) {
            min = RMath::absolute(static_cast<short>(pCommand->P));
            max = RMath::absolute(static_cast<short>(pCommand->S));
        }
        if (min < 500)
            min = 500; // Weniger ist in jedem fall sinnfrei, selbst mit ninjaflex und digit homing
        if (max < min)
            max = min; // Geht: flowsprung.
        profile.minDigits = min;
        profile.maxDigits = max;
    }

    if (pCommand->hasE()) {
        int32_t e;
        if (!MotionNumericDomain::clampTruncated(pCommand->E, DigitCompensation::minimumExtrusionPercent, DigitCompensation::maximumPercent, e)) return;
        profile.extrusionPercent = int8_t(e);
    }

    if (pCommand->hasF()) {
        int32_t f;
        if (!MotionNumericDomain::clampTruncated(pCommand->F, DigitCompensation::minimumSpeedPercent, DigitCompensation::maximumPercent, f)) return;
        profile.speedPercent = int8_t(f);
    }

    Printer::digitCompensation.setFlowProfile(profile);
    profile = Printer::digitCompensation.flowProfile(); // report the admitted coupled pair
    Com::printFLN(PSTR("[S|P] Flow CMP min: "), profile.minDigits);
    Com::printFLN(PSTR("[S|P] Flow CMP max: "), profile.maxDigits);
    Com::printFLN(PSTR("[E]   Flow CMP %: "), profile.extrusionPercent);
    Com::printFLN(PSTR("[F]   Feed CMP %: "), profile.speedPercent);
}

} // namespace GCodeCommands
