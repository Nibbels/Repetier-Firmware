#pragma once

#include <stdint.h>

namespace CaseFan {

void initialize();
void turnOn();
void overrideOutput(bool on);
void cutForReset();
void requestOff(bool inhibitAutomatic);
void setOffDelay(uint32_t delayMs);
void updateFromHotendTargets();
void service();

}

