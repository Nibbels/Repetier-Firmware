#pragma once

#include <stdint.h>
#include "BoardConfiguration.h"

namespace AccessoryOutputs {
enum class Output : uint8_t {
    CaseLight, Mains, X19, Fet1, Fet2,
};
// Stage validated settings before boot configures the GPIOs.
char state(Output output);
void stage(Output output, char value);
void apply(Output output);
void applyAuto(bool cooling);
void set(Output output, char value);
void toggle(Output output);
void initializeBoardOutputs();
void cutForReset();
void initializeCaseLight();
} // namespace AccessoryOutputs
