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

// Machine integration facade and service instances; individual motion, job and compensation owners define their own state.

#ifndef PRINTER_H
#define PRINTER_H

#include "HAL.h"
#include "MotorWake.h"
#include "RMath.h"
#include "Commands.h"
#include "Extruder.h"
#include "Ui.h"
#include "RF.h"

#include "ManualMotion.h"
#include "GCodeModes.h"

#include "ZOffset.h"
#include "SenseOffsetControl.h"
#include "ZMotion.h"
#include "PrintLayers.h"
#include "PrintPause.h"
#include "PrintJob.h"
#include "MachineInactivity.h"
#include "IdleStatus.h"
#include "DigitCompensation.h"
#include "PressureProtection.h"
#include "PreheatProfiles.h"
#include "StrainGauge.h"
#include "StartLine.h"
#include "ExtrusionPlanner.h"
#include "ExtrusionCompensation.h"
#include "ExtrusionOutput.h"
#include "MoveTarget.h"
#include "WobbleCorrection.h"
#include "CartesianPlanner.h"
#include "XYMotion.h"

// ##########################################################################################
// ##   status flags
// ##########################################################################################

#define PRINTER_FLAG0_STEPPER_DISABLED 1
#define PRINTER_FLAG0_LEGACY_SIMULATION_REJECTED 2
#define PRINTER_FLAG0_TEMPSENSOR_DEFECT 4
#define PRINTER_FLAG0_MANUAL_MOVE_MODE 16
#define PRINTER_FLAG0_LARGE_MACHINE 128

#define PRINTER_FLAG1_ANIMATION 4
#define PRINTER_FLAG1_ALLSWITCHEDOFF 8
#define PRINTER_FLAG1_UI_ERROR_MESSAGE 16

#define PRINTER_FLAG3_X_HOMED 1  // flag3 alike original repetier
#define PRINTER_FLAG3_Y_HOMED 2  // flag3 alike original repetier

namespace EepromZones {bool machineSettingsReady();}
class Printer {
    static uint8_t menuMode_;
    static float axisStepsPerMM_[4];
    static float axisMMPerSteps_[4];
    static float maxFeedrate_[4];
    static float homingFeedrate_[3];
    static float axisLengthMM_[3];
    static float maxAccelerationMMPerSquareSecond_[4];
    static float maxTravelAccelerationMMPerSquareSecond_[4];
    static long maxSoftEndstopSteps_[2];
    static uint32_t maxPrintAccelerationStepsPerSquareSecond_[4];
    static uint32_t maxTravelAccelerationStepsPerSquareSecond_[4];
    static float maxXYJerk_;
    static float maxZJerk_;
    static uint8_t flag0, flag1, flag3;
    // Low two bits are the verified XY references. The next two record
    // which references a failed tool correction must recover by homing.
    static constexpr uint8_t toolHomingShift = 2;
    static void setXYHomed(uint8_t axisBit, bool homed) {
        if (homed) {
            flag3 |= axisBit;
#if NUM_EXTRUDER > 1
            flag3 &= ~(axisBit << toolHomingShift);
#endif
        } else {
            flag3 &= ~axisBit;
        }
    }
    static float feedrate; // Last requested feedrate (mm/s, including multiplier).
    static int feedrateMultiply;
    static float menuExtrusionFactor;
    static char ZMode; // Display scale, independent of physical Z correction.

public:
    static ExtrusionOutput extrusionOutput;
    static PreheatProfiles preheatProfiles;

    // Set raw calibration and publish the derived limits with updateDerivedParameter().
    static float stepsPerMm(uint8_t axis) { return axisStepsPerMM_[axis]; }
    static void setStepsPerMm(uint8_t axis, float value) { axisStepsPerMM_[axis] = value; }
    static float mmPerStep(uint8_t axis) { return axisMMPerSteps_[axis]; }
    static float axisMaxFeedrate(uint8_t axis) { return maxFeedrate_[axis]; }
    static void setAxisMaxFeedrate(uint8_t axis, float value) { maxFeedrate_[axis] = value; }
    static float axisHomingFeedrate(uint8_t axis) { return homingFeedrate_[axis]; }
    static void setAxisHomingFeedrate(uint8_t axis, float value) { homingFeedrate_[axis] = value; }
    static float axisLengthMm(uint8_t axis) { return axisLengthMM_[axis]; }
    static void setAxisLengthMm(uint8_t axis, float value) { axisLengthMM_[axis] = value; }
    static float printAcceleration(uint8_t axis) { return maxAccelerationMMPerSquareSecond_[axis]; }
    static void setPrintAcceleration(uint8_t axis, float value) { maxAccelerationMMPerSquareSecond_[axis] = value; }
    static float travelAcceleration(uint8_t axis) { return maxTravelAccelerationMMPerSquareSecond_[axis]; }
    static void setTravelAcceleration(uint8_t axis, float value) { maxTravelAccelerationMMPerSquareSecond_[axis] = value; }
    static void setAccelerationFromGCode(GCode* com);
    static long xyMaxSteps(uint8_t axis) { return maxSoftEndstopSteps_[axis]; }
    static float xyJerkLimit() { return maxXYJerk_; }
    static void setXYJerkLimit(float value) { maxXYJerk_ = value; }
    static float zJerkLimit() { return maxZJerk_; }
    static void setZJerkLimit(float value) { maxZJerk_ = value; }
    static const uint32_t* accelerationSteps(bool printing) {
        return printing ? maxPrintAccelerationStepsPerSquareSecond_ : maxTravelAccelerationStepsPerSquareSecond_;
    }
    static void applyToolMotionSettings(float stepsPerMm, float feedrate, float acceleration) {
        axisStepsPerMM_[E_AXIS] = stepsPerMm;
        axisMMPerSteps_[E_AXIS] = 1.0f / stepsPerMm;
        maxFeedrate_[E_AXIS] = feedrate;
        maxTravelAccelerationMMPerSquareSecond_[E_AXIS] = acceleration;
        maxAccelerationMMPerSquareSecond_[E_AXIS] = acceleration;
        const auto accelerationSteps = uint32_t(acceleration * stepsPerMm);
        maxTravelAccelerationStepsPerSquareSecond_[E_AXIS] = accelerationSteps;
        maxPrintAccelerationStepsPerSquareSecond_[E_AXIS] = accelerationSteps;
    }

    static GCodeModes gcodeModes;
    static float requestedFeedrate() { return feedrate; }
    static int feedrateMultiplier() { return feedrateMultiply; }
    static float flowMultiplier() { return menuExtrusionFactor; }
    // Commands clamps the factor before publishing the coupled speed/multiplier.
    static void setFeedrateMultiplier(int factor) {
        feedrate *= (float)factor / (float)feedrateMultiply;
        feedrateMultiply = factor;
    }
    static void setFlowMultiplier(float factor) { menuExtrusionFactor = factor; }
    static char zDisplayMode() { return ZMode; }
    static void restoreZDisplayMode(char mode) { ZMode = mode; }
    static void toggleZDisplayMode() { ZMode = ZMode == 1 ? 2 : 1; }

    static ZOffset zOffset;
    static SenseOffsetControl senseOffsetControl;
    static ZMotion zMotion;
    static PrintLayers layers;
    static DigitCompensation digitCompensation;
    static PressureProtection pressureProtection;
    static StrainGauge strainGauge;
    static StartLine startLine;
    static ExtrusionPlanner extrusionPlanner;
    static ExtrusionCompensation extrusionCompensation;
    static MoveTarget moveTarget;
    static WobbleCorrection wobbleCorrection;
    static CartesianPlanner cartesianPlanner;
    static XYMotion xyMotion;
    static PrintPause pause;
    static PrintJob printJob;
    static MachineInactivity inactivity;
    static IdleStatus idleStatus;
    static int32_t manualExtrusionSteps();

    static volatile char blockAll;




    static bool toolHomingRequired() {
#if NUM_EXTRUDER > 1
        return (flag3 >> toolHomingShift) != 0;
#else
        return false;
#endif
    }
#if NUM_EXTRUDER > 1
    static void requireToolHoming(uint8_t axes) {
        flag3 |= axes << toolHomingShift;
        setHomed(axes & PRINTER_FLAG3_X_HOMED ? 0 : -1,
                 axes & PRINTER_FLAG3_Y_HOMED ? 0 : -1, -1);
    }
#endif
    static bool movementUnlocked() {
        if(!EepromZones::machineSettingsReady())return false;
        return movementUnlocked_ && !toolHomingRequired();
    }
    static void allowMovement() {
        if(!EepromZones::machineSettingsReady())return;
        movementUnlocked_=true;
    }
    static void lockMovement() { movementUnlocked_ = false; }



    static INLINE void setMenuMode(uint8_t mode, bool on) {
        if (on)
            menuMode_ |= mode;
        else
            menuMode_ &= ~mode;
    } // setMenuMode

    static INLINE uint8_t activeMenuModes() {
        return menuMode_ | (printJob.isBusy() ? MENU_MODE_PRINTING : 0);
    }

    static INLINE bool isMenuMode(uint8_t mode) {
        return (activeMenuModes() & mode) == mode;
    } // isMenuMode


    /** \brief Disable stepper motor for x direction. */
    static INLINE void disableXStepper() {
        {
            InterruptProtectedBlock wakeLock;
            motorWake.beforeDisable(1);
            WRITE(X_ENABLE_PIN, !X_ENABLE_ON);
        }

        // when the stepper is disabled we loose our home position because somebody else can move our mechanical parts
        setHomed(false, -1, -1);
        InterruptProtectedBlock noInts; //HAL::forbidInterrupts();

        Printer::setXAxisSteps(0, 0.0f);
        Printer::xyMotion.setMotorSteps(X_AXIS, 0);
        Printer::resetDirectAxis(X_AXIS);

        noInts.unprotect(); //HAL::allowInterrupts();
        pause.cancel();

        Commands::printCurrentPosition();
    } // disableXStepper

    /** \brief Disable stepper motor for y direction. */
    static INLINE void disableYStepper() {
        {
            InterruptProtectedBlock wakeLock;
            motorWake.beforeDisable(2);
            WRITE(Y_ENABLE_PIN, !Y_ENABLE_ON);
        }

        // when the stepper is disabled we loose our home position because somebody else can move our mechanical parts
        setHomed(-1, false, -1);

        InterruptProtectedBlock noInts; //HAL::forbidInterrupts();

        Printer::setYAxisSteps(0, 0.0f);
        Printer::xyMotion.setMotorSteps(Y_AXIS, 0);
        Printer::resetDirectAxis(Y_AXIS);

        noInts.unprotect(); //HAL::allowInterrupts();
        pause.cancel();

        Commands::printCurrentPosition();
    } // disableYStepper

    /** \brief Disable stepper motor for z direction. */
    static INLINE void disableZStepper() {
        InterruptProtectedBlock noInts;
        zMotion.clearScanAndCorrection();
        noInts.unprotect();

        // when the stepper is disabled we loose our home position because somebody else can move our mechanical parts
        setHomed(-1, -1, false); // disable CMP mit wait ist bei unhome Z mit drin. //Printer::disableCMPnow(true); //fahre vom heizbett auf 0 bevor stepper aus.

        {
            InterruptProtectedBlock wakeLock;
            motorWake.beforeDisable(4);
            WRITE(Z_ENABLE_PIN, !Z_ENABLE_ON);
        }

        const int32_t calibratedOneMM = int32_t(stepsPerMm(Z_AXIS));
        noInts.protect();
        Printer::setZAxisSteps(0, 0.0f);
        zMotion.setMotorReference(0);
        zMotion.resetDirectPosition();

        layers.clearConfirmedLayers(calibratedOneMM);

        noInts.unprotect();
        pause.cancel();

        Commands::printCurrentPosition();
    } // disableZStepper

    /** \brief Enable stepper motor for x direction. */
    static INLINE void assertXStepper() {
        WRITE(X_ENABLE_PIN, X_ENABLE_ON);
    }  // assertXStepper

    /** \brief Enable stepper motor for y direction. */
    static INLINE void assertYStepper() {
        WRITE(Y_ENABLE_PIN, Y_ENABLE_ON);
    }  // assertYStepper

    /** \brief Enable stepper motor for z direction. */
    static bool zStepperEnabled() { return motorWake.readyFor(4); }

    static INLINE void assertZStepper() {
        WRITE(Z_ENABLE_PIN, Z_ENABLE_ON);
    }  // assertZStepper

    static INLINE void setXDirection(bool positive) {
        if (positive) {
            // extruder moves to the right
            WRITE(X_DIR_PIN, !INVERT_X_DIR);
        } else {
            // extruder moves to the left
            WRITE(X_DIR_PIN, INVERT_X_DIR);
        }
    } // setXDirection

    static INLINE void setYDirection(bool positive) {
        if (positive) {
            // heat bed moves to the front
            WRITE(Y_DIR_PIN, !INVERT_Y_DIR);
        } else {
            // heat bed moves to the back
            WRITE(Y_DIR_PIN, INVERT_Y_DIR);
        }
    } // setYDirection

    static INLINE void startXStep(int8_t dir) {
        WRITE(X_STEP_PIN, HIGH);
        Printer::xyMotion.recordMotorStep(X_AXIS, dir);
    } // startXStep

    static INLINE void startYStep(int8_t dir) {
        WRITE(Y_STEP_PIN, HIGH);
        Printer::xyMotion.recordMotorStep(Y_AXIS, dir);
    } // startYStep

    static INLINE void endYStep(void) {
        WRITE(Y_STEP_PIN, LOW);
    } // endZStep

    static INLINE void endXStep(void) {
        WRITE(X_STEP_PIN, LOW);
    } // endZStep

    static INLINE void endXYZSteps() {
        endXStep();
        endYStep();
        ZMotion::finishPulse();
    } // endXYZSteps

    static INLINE bool getYDirectionIsPos() {
        return ((READ(Y_DIR_PIN) != 0) ^ INVERT_Y_DIR);
    } // getYDirection

    static INLINE bool getXDirectionIsPos() {
        return ((READ(X_DIR_PIN) != 0) ^ INVERT_X_DIR);
    } // getXDirection

    static INLINE uint8_t isLargeMachine() {
        return flag0 & PRINTER_FLAG0_LARGE_MACHINE;
    } // isLargeMachine

    static INLINE void setLargeMachine(uint8_t b) {
        flag0 = (b ? flag0 | PRINTER_FLAG0_LARGE_MACHINE : flag0 & ~PRINTER_FLAG0_LARGE_MACHINE);
    } // setLargeMachine

    static INLINE uint8_t isAxisHomed(int8_t b) //X_AXIS 0, Y_AXIS 1, Z_AXIS 2
    {
        switch (b) {
        case X_AXIS: {
            return (flag3 & PRINTER_FLAG3_X_HOMED);
        }
        case Y_AXIS: {
            return (flag3 & PRINTER_FLAG3_Y_HOMED);
        }
        case Z_AXIS: {
            return zMotion.isHomed();
        }
        }
        return 0;
    } // isAxisHomed

    static inline uint8_t isZHomeSafe() // Experimentelle funktion, die nicht viel abdeckt, das ist ein test. ... TODO: merge with function isHomingAllowed
    {
        bool problematisch = false;
        if (bedMeshHighestZSteps() > 0)
            problematisch = true; // Wenn mesh positiv, dann evtl. problem
        if (isAxisHomed(Y_AXIS) && Printer::xyMotion.motorSteps(Y_AXIS) <= 5 * YAXIS_STEPS_PER_MM)
            problematisch = false; // Vorherige Probleme egal, wenn bett nach hinten gefahren
        if (heatBedScanRunning())
            problematisch = false; // Das homing passiert in Z einzeln, liegt aber neben dem Bett.
        if (problematisch)
            return 0; // Während Z-Scan gibts einen homeZ, der ist aber nicht relevant, den case gibts nicht!
        else
            return 1;
    } // isZHomeSafe

    static int8_t anyHomeDir(uint8_t axis);
    static bool anyEndstop(uint8_t axis);
    static int8_t checkHome(int8_t axis); // M3028 homing repeatability test.

    static INLINE bool areAxisHomed() //X_AXIS && Y_AXIS && Z_AXIS
    {
        return (bool)(Printer::isAxisHomed(Z_AXIS) && Printer::isAxisHomed(Y_AXIS) && Printer::isAxisHomed(X_AXIS));
    } // areAxisHomed

    static inline void setHomed(int8_t x = -1, int8_t y = -1, int8_t z = -1) {
        if (x != -1) {
            x = printJob.commandsBlocked() ? false : x; // A stop can interrupt homing.
            setXYHomed(PRINTER_FLAG3_X_HOMED, x);
        }
        if (y != -1) {
            y = printJob.commandsBlocked() ? false : y;
            setXYHomed(PRINTER_FLAG3_Y_HOMED, y);
        }
        if (z != -1)
            zMotion.setHomed(!printJob.commandsBlocked() && z);
        if (x == false)
            xyMotion.clearQueuedOvertravel(X_AXIS);
        if (y == false)
            xyMotion.clearQueuedOvertravel(Y_AXIS);
        if (!areAxisHomed())
            disableCMPnow(true);
    }  // setHomed

    static INLINE uint8_t isAllSwitchedOff() {
        return flag1 & PRINTER_FLAG1_ALLSWITCHEDOFF;
    } // isAllSwitchedOff

    static INLINE void setAllSwitchedOff(uint8_t b) {
        flag1 = (b ? flag1 | PRINTER_FLAG1_ALLSWITCHEDOFF : flag1 & ~PRINTER_FLAG1_ALLSWITCHEDOFF);
    } // setAllSwitchedOff

    static INLINE uint8_t isAnimation() {
        return flag1 & PRINTER_FLAG1_ANIMATION;
    } // isAnimation

    static INLINE void setAnimation(uint8_t b) {
        flag1 = (b ? flag1 | PRINTER_FLAG1_ANIMATION : flag1 & ~PRINTER_FLAG1_ANIMATION);
    } // setAnimation

    static INLINE uint8_t isUIErrorMessage() {
        return flag1 & PRINTER_FLAG1_UI_ERROR_MESSAGE;
    } // isUIErrorMessage

    static INLINE void setUIErrorMessage(uint8_t b) {
        flag1 = (b ? flag1 | PRINTER_FLAG1_UI_ERROR_MESSAGE : flag1 & ~PRINTER_FLAG1_UI_ERROR_MESSAGE);
    } // setUIErrorMessage

    static INLINE void toggleAnimation() {
        setAnimation(!isAnimation());
    } // toggleAnimation

    static INLINE bool isXMinEndstopHit() {
        return READ(X_MIN_PIN) == LOW;
    }  // isXMinEndstopHit

    static INLINE bool isYMinEndstopHit() {
        return READ(Y_MIN_PIN) == LOW;
    }  // isYMinEndstopHit

    static INLINE bool isZMinEndstopHit() {
        return ZMotion::minSwitchHit();
    }  // isZMinEndstopHit

    static INLINE bool isXMaxEndstopHit() {
        return Printer::xyMotion.motorSteps(X_AXIS) >= Printer::xyMaxSteps(X_AXIS);
    }  // isXMaxEndstopHit

    static INLINE bool isYMaxEndstopHit() {
        return Printer::xyMotion.motorSteps(Y_AXIS) >= Printer::xyMaxSteps(Y_AXIS);
    }  // isYMaxEndstopHit

    static inline bool isZMaxEndstopHit() {
        return zMotion.maxEndstopHit();
    }  // isZMaxEndstopHit

    static inline int32_t softwareEndstopSteps(uint8_t axis) {
        return axis == Z_AXIS ? zMotion.maxSteps() : maxSoftEndstopSteps_[axis];
    }

    static INLINE bool isMinEndstopHit(uint8_t axis) {
        if (axis == X_AXIS)
            return isXMinEndstopHit();
        if (axis == Y_AXIS)
            return isYMinEndstopHit();
        if (axis == Z_AXIS)
            return isZMinEndstopHit();
        return false;
    }
    static INLINE bool isXYMaxEndstopHitLocked(uint8_t axis) {
        return xyMotion.motorStepsLocked(axis) >= xyMaxSteps(axis);
    }

    static INLINE bool areAllSteppersDisabled() {
        return flag0 & PRINTER_FLAG0_STEPPER_DISABLED;
    } // areAllSteppersDisabled

    static INLINE void markAllSteppersDisabled() {
        flag0 |= PRINTER_FLAG0_STEPPER_DISABLED;

#if FAN_BOARD_PIN > -1
        HAL::setBoardFan(false);
#endif // FAN_BOARD_PIN
    }  // markAllSteppersDisabled

    static INLINE void unmarkAllSteppersDisabled() {
        flag0 &= ~PRINTER_FLAG0_STEPPER_DISABLED;

#if FAN_BOARD_PIN > -1
        HAL::setBoardFan(true);
#endif // FAN_BOARD_PIN
    }  // unmarkAllSteppersDisabled

    static void disableAllSteppersNow() {
        invalidatePanelJog();
        if (!areAllSteppersDisabled()) {
            UI_STATUS_UPD(UI_TEXT_STEPPER_DISABLED);
        }
        lockMovement(); // Homing or a panel key authorizes the next move.
        disableXStepper();
        disableYStepper();
        disableZStepper();
        markAllSteppersDisabled();
        Extruder::disableAllExtruders();
    } // disableAllSteppersNow

    // Both causes are sticky until hardware restart. Neither is a debug flag.
    static void latchOutputInhibit(bool thermalFault);
    static bool isAnyTempsensorDefect() { return flag0 & PRINTER_FLAG0_TEMPSENSOR_DEFECT; }
    static bool legacySimulationRejected() { return flag0 & PRINTER_FLAG0_LEGACY_SIMULATION_REJECTED; }
    static bool heatingInhibited() {
        if(printJob.emergencyLocked())return true;
        if(!EepromZones::machineSettingsReady())return true;
        return flag0 & (PRINTER_FLAG0_TEMPSENSOR_DEFECT | PRINTER_FLAG0_LEGACY_SIMULATION_REJECTED);
    }

    static INLINE bool isManualMoveMode() {
        return (flag0 & PRINTER_FLAG0_MANUAL_MOVE_MODE);
    } // isManualMoveMode

    static INLINE void setManualMoveMode(bool on) {
        flag0 = (on ? flag0 | PRINTER_FLAG0_MANUAL_MOVE_MODE : flag0 & ~PRINTER_FLAG0_MANUAL_MOVE_MODE);
    } // setManualMoveMode

    static inline float currentZPositionMM() {
        if (Printer::ZMode == Z_VALUE_MODE_Z_MIN) {
            // show the Enstop distance
            return zMotion.motorSteps() * Printer::mmPerStep(Z_AXIS);
        }

        // Z_VALUE_MODE_LAYER:
        // show the G-Code Commanded Z
        return zMotion.nominalSteps() * Printer::mmPerStep(Z_AXIS);
    } // currentZPositionMM

#if NUM_EXTRUDER > 1
    static INLINE float getMaxExtruderOffsetMM(uint8_t axis) {
        float off = 0.0f;
        // Reposition extruder that way, that all extruders can be selected at home pos.
        for (uint8_t i = 0; i < NUM_EXTRUDER; i++)
            off = RMath::max(off, fabs(extruder[i].offsetMM[axis]));

        return off;
    }
#endif

    static void updateXYTravelLimits();
    static void updateDerivedParameter();
    static void switchEverythingOff();
    static void applyAdvanceSettings();

    // Reference publication: caller holds the IRQ lock and has prepared mm.
    // Never convert steps or change calibration inside this transaction.
    static INLINE void setXAxisSteps(int32_t x, float mm) {
        cartesianPlanner.setAxisSteps(X_AXIS, x);
        xyMotion.setNominalSteps(X_AXIS, x);
        moveTarget.setMachineMM(X_AXIS, mm);
        wobbleCorrection.clearAxis(X_AXIS);
    }
    static INLINE void setYAxisSteps(int32_t y, float mm) {
        cartesianPlanner.setAxisSteps(Y_AXIS, y);
        xyMotion.setNominalSteps(Y_AXIS, y);
        moveTarget.setMachineMM(Y_AXIS, mm);
        wobbleCorrection.clearAxis(Y_AXIS);
    }
    static INLINE void setZAxisSteps(int32_t z, float mm) {
        zMotion.setNominalSteps(z);
        cartesianPlanner.setAxisSteps(Z_AXIS, z);
        moveTarget.setMachineMM(Z_AXIS, mm);
    }
    static INLINE void setEPositionMM(float e, float remainder = 0.0f) {
        moveTarget.setMachineMM(E_AXIS, e, remainder);
        extrusionPlanner.setLogicalPosition({e, remainder});
    }

    static INLINE void stopDirectAxis(uint8_t axis) {
        if (axis == Z_AXIS)
            zMotion.stopDirectMove();
        else if (axis == E_AXIS)
            extruderDirect.stop();
        else
            xyMotion.stopDirect(axis);
    }
    static INLINE void resetDirectAxis(uint8_t axis) {
        if (axis == Z_AXIS)
            zMotion.resetDirectPosition();
        else if (axis == E_AXIS)
            extruderDirect.reset();
        else
            xyMotion.resetDirect(axis);
    }
    static INLINE const DirectPosition& directPosition(uint8_t axis) {
        if (axis == Z_AXIS)
            return zMotion.directPosition();
        return axis == E_AXIS ? extruderDirect : xyMotion.directPosition(axis);
    }
    static INLINE const DirectPosition* directPositionForSnapshot(uint8_t axis) {
        const DirectPosition* position = &directPosition(axis);
#ifdef __AVR__
        // Finish axis selection and stride arithmetic before masking interrupts.
        asm volatile("" : "+r"(position) :: "memory");
#endif
        return position;
    }
    static INLINE int32_t directSteps(uint8_t axis) {
        const DirectPosition* position = directPositionForSnapshot(axis);
        InterruptProtectedBlock lock;
        return position->steps();
    }

    static int32_t getPlannedDirectAxisSteps(uint8_t axis) {
        InterruptProtectedBlock noInts;
        int32_t plannedAxisSteps = axis == Z_AXIS ? zMotion.nominalStepsLocked() : xyMotion.nominalStepsLocked(axis);
        plannedAxisSteps += directPosition(axis).target();
        noInts.unprotect();

        return plannedAxisSteps;
    }

    static void setup();
    static void setFeedrate(float feedrate);
    static bool queueGCodeCoordinates(GCode* com);
    // Single-axis internal G1, with modal coordinates and F in mm/min.
    static bool queueInternalAxisMove(uint8_t axis, float value, float feedrateMmMin = 0);
    static void queueFloatCoordinates(float x, float y, float z, float e, float feedrate);
    static bool queueRelativeStepsCoordinates(long x, long y, long z, long e, float feedrate, bool waitEnd, QueueMoveMode mode = QueueMoveMode::Ordinary);
    static bool queueRelativeMMCoordinates(float x, float y, float z, float e, float feedrate, bool waitEnd,
                                           QueueMoveMode mode = QueueMoveMode::Ordinary, uint16_t xyAccelerationLimit = 0);
    static void offsetRelativeStepsCoordinates(int32_t dx, int32_t dy, int32_t dz, int32_t de, DirectMoveMode configuration = DirectMoveMode::Configured);
    static bool canStartPanelJog();
    static bool startPanelJog(int8_t x, int8_t y, int8_t z, bool held);
    static bool panelJogActive();
    static void releasePanelJog();
    static void servicePanelJog();
    static void invalidatePanelJog();
    static void homeDigits();
    static bool homeAxis(bool xaxis, bool yaxis, bool zaxis);
    static void homeAxesAndEnableCompensation(bool xaxis, bool yaxis, bool zaxis);
    static void setOrigin(float xOff, float yOff, float zOff);
    static void updateWobbleFixOffsets();
    static void updateWobbleFixOffsets(WobbleCorrection& correction);
    static int32_t prepareDestinationSteps(uint8_t axis);
    static bool prepareDestinationSteps(uint8_t axis, MoveTarget& target,
                                        WobbleCorrection& correction, int32_t& result);

    static INLINE float getDirectMM(uint8_t axis) {
        const DirectPosition* position = directPositionForSnapshot(axis);
        InterruptProtectedBlock lock;
        const int32_t target = position->target();
        lock.unprotect();
        return target * Printer::mmPerStep(axis);
    } // getDirectMM

    static INLINE uint8_t getFanSpeed(bool percent = false) {
        if (!percent)
            return HAL::partFanSpeed(); //int
        if (!HAL::partFanSpeed())
            return 0; //0%
        if (HAL::partFanSpeed() <= 3)
            return 1;                                       //1%
        return (uint8_t)(((uint16_t)HAL::partFanSpeed() * 100) / 255); //%
    }                                                       // getFanSpeed

    static void enableSenseOffsetnow(void);
    static bool needsCMPwait(void);
    static void enableCMPnow(void);
    static void admitPrintMotion();
    // Scan admission closes Z and ECMP together without entering a foreground wait.
    static inline void disableCMPnow() {
        InterruptProtectedBlock lock;
        zMotion.disableCompensationLocked();
        extrusionCompensation.publishRatio(0);
    }
    static void disableCMPnow(bool wait);

    static void stopPrint();
    static void finishPrintStop();
    // Thermal caller has latched output inhibition and removed heater duty.
    static void stopForThermalFault();
    static void stopForTransportFault();
    // Timer1 latches the terminal guard and revokes outputs; foreground cleans up.
    static void latchMotionFault();
    static void finishMotionFault();
private:
    // Cold shared terminal paths: retain one linked implementation rather
    // than specializing the same irreversible output cut / disposal per caller.
    static void stopTerminalMotionLocked() __attribute__((noinline, noclone));
    static void discardTerminalMotionLocked() __attribute__((noinline, noclone));
public:
private:
    static void revokeHeaterOutputsLocked();
    static void clearHeaterTargets();
public:
    static bool checkPlayKey(void);
    static void showConfiguration();

private:
    static bool movementUnlocked_;
    static DirectPosition extruderDirect;

    static void homeXYAxis(uint8_t axis);
    static void homeZAxis();
};

#endif // PRINTER_H
