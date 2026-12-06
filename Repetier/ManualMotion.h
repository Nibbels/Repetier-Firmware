#ifndef MANUAL_MOTION_H
#define MANUAL_MOTION_H

#include <stdint.h>

// Only a G28 leg may move with an unresolved tool origin. Its endstop
// handling is independent: Z release moves use the ordinary travel policy.
enum class QueueMoveMode : uint8_t { Ordinary, StopAtEndstop, Homing, HomingToEndstop };

// Foreground direct-move admission and feedrate selection, not a queued command.
enum class DirectMoveMode : uint8_t { Configured = 0, Homing, PauseExtrusion };


#endif
