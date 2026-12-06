#ifndef DISPLAY_MODES_H
#define DISPLAY_MODES_H

// Shared menu-state bits used by the panel and print lifecycle.
constexpr int MENU_MODE_PAUSED = 4;
constexpr int MENU_MODE_PRINTING = 16;

// Stored Z display values. The existing 1/2 toggle and default 3 are independent.
constexpr int Z_VALUE_MODE_Z_MIN = 1; // show the distance to Z-min
constexpr int Z_VALUE_MODE_LAYER = 3; // show the nominal layer height

#endif
