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

#pragma once

#include <stdint.h>

class MoveQueue;
class MoveTarget;
class PrintLine;

class MotionPlanner {
public:
    static bool prepareMove(PrintLine& move, const float axisDistanceMM[4], float feedrate, const MoveQueue& queue);
    // Checked preparation is for unpublished slots only.
    // The optional per-axis XY cap is combined with calibrated limits before
    // the single primary-step projection. Zero retains ordinary preparation.
    static bool prepareCheckedMove(PrintLine& move, const float axisDistanceMM[4], float feedrate, uint8_t queuedEntries,
                                   bool ordinaryHost = false, uint16_t xyAccelerationLimit = 0, const float* requestedESteps = nullptr,
                                   const MoveTarget* draft = nullptr);
    static void recordSupply(const PrintLine& move);
    static void unfittedRampSteps(const PrintLine& move, uint32_t& acceleration, uint32_t& deceleration);
    static __attribute__((noinline)) void updateLookahead(MoveQueue& queue);

private:
    static bool prepareAcceleration(PrintLine& move, uint16_t xyAccelerationLimit);
    static float safeSpeed(PrintLine& move);
    static uint16_t limitJunction(const PrintLine& previous, PrintLine& next, uint32_t previousSteps);
};

