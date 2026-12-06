#pragma once

#include <stdint.h>

struct ScanSettings {
    // Factory lift before probing; the active value is persisted independently.
    static constexpr float defaultLiftMm = 1.0f;

    struct Axis {
        long startSteps = 0;
        long strideSteps = 0;
        long maxPositionSteps = 0;
    };

    constexpr explicit ScanSettings(float initialLiftMm) : startLiftMm(initialLiftMm) {}

    Axis x;
    Axis y;
    float startLiftMm;
    short fastApproachSteps = 0;
    short fastRetreatSteps = 0;
    short slowRetreatSteps = 0;
    uint16_t maxTravelSteps = 0;
    unsigned short fastStepDelayMs = 1;
    unsigned short slowStepDelayMs = 100;
    unsigned short idleDelayMs = 250;
    unsigned short contactPressureDelta = 10;
    unsigned short retryPressureDelta = 5;
    short idlePressureMin = -7500;
    short idlePressureMax = 7500;
    // Digit Homing also uses these before any scan refreshes the geometry.
    char pressureReadCount = 3;
    unsigned short pressureReadDelayMs = 15;
    short pressureTolerance = 15;
};

// Active persisted lift; implementation in ScanSettings.cpp.
float scanStartLiftMm();
void setScanStartLiftMm(float liftMm);
