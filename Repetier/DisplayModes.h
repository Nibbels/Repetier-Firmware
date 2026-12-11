#pragma once

// Shared menu-state bits used by the panel and print lifecycle.
constexpr int MENU_MODE_PAUSED = 4;
constexpr int MENU_MODE_PRINTING = 16;
// Panel-only derived states; keep the print lifecycle's historic bits unchanged.
constexpr int MENU_MODE_RUNNING = 32;
constexpr int MENU_MODE_HOMING = 64;
constexpr int MENU_MODE_PAUSE_TRANSITION = 128;
constexpr int MENU_MODE_BUSY = MENU_MODE_PRINTING | MENU_MODE_PAUSED | MENU_MODE_HOMING;
