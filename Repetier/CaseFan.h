#pragma once

#include <stdint.h>

namespace CaseFan {

bool enabled();
void setEnabled(bool on);
// Restore the mode before GPIO initialization, without applying an output.
void restoreEnabled(bool on);
void initialize();
void turnOn();
void overrideOutput(bool on);
void cutForReset();
void requestOff(bool inhibitAutomatic);
// Validate the full signed host value before changing the delay.
bool setOffDelaySeconds(int32_t seconds);
void updateFromHotendTargets();
void service();

}

