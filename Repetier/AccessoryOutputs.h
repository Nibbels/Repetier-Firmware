#pragma once

#include <stdint.h>
#include "BoardConfiguration.h"

namespace AccessoryOutputs {
enum class Output : uint8_t {
    CaseLight, Mains, Fet1, Fet2,
#if FET3_IS_ACCESSORY
    Fet3,
#endif
};
// Keep EEPROM staging distinct from GPIO application; raw char values preserve the ABI.
char state(Output output);
void stage(Output output, char value);
void apply(Output output);
void set(Output output, char value);
void toggle(Output output);
void initializeBoardOutputs();
void cutForReset();
void initializeCaseLight();
} // namespace AccessoryOutputs
