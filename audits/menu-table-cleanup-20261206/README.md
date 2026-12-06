# Menu-table cleanup — Task0032/0041 preparation

## Current resumption

1. **Goal / acceptance:** remove equivalent menu-link definitions and duplicate direct-action validation. Derive and store menu counts in one byte, preserving all links, modes, action IDs, text, navigation, confirmation, bounds and panel geometry.
2. **Basis:** inspected integration commit `098b95d1238919071d9abb8734904c4ddfa607c9`; this is an isolated review candidate, not qualified integration. Primary Task0032/0039 remains the sole production integrator. #158, #159 and #160 touch related files. Their changes are not reverted or superseded.
3. **Secured changes:** `UI_MENU_LINK[_FILTER]` replaces both old link spellings; unfiltered direct/modify action wrappers call the filtered form with zero masks. Identical direct-action validation retained once. `uiMenuEntryCount` derives all page/menu counts from actual Flash arrays and rejects values outside 1..255 at compile time. `UIMenuData::numEntries` is uint8_t; all three consumers use byte reads, renderer index is uint8_t (the last valid index is at most 254). The action id, Flash pointers, entry layout, texts and filter data are unchanged. Existing UI workflow replay uses the actual menu record and checks the 255/256 boundary; formatter replay retains the same extracted behavior with updated anchors. No hardware run or flashing.
4. **Next:** inspect exact hosted canonical, native/CMake/pair and supplemental results and compare four linked raw Flash/global SRAM/recovery resources. Reconcile #158/#159/#160 after their selected integration and rerun required checks on latest target. Do not independently merge over the Task0032 owner. No release authorization.

## Source and expected effects

The old AVR record has 1-byte type, 2-byte action id, 2-byte count and 2-byte near Flash pointer (7 bytes); the proposed record has a 1-byte count (6 bytes). The source contains 20 submenu declarations plus info/action pages, some under board-specific conditions. One byte per emitted record is a layout expectation, not a measured total Flash saving or timing bound. The source change removes duplicate macro implementations without claiming savings from preprocessor-only cleanup. Preserve the existing direct navigation/restart exclusion (OK, BACK, NEXT, PREVIOUS, RIGHT, RF_CONTINUE and TOPMENU bit). The existing complete UI workflows compile actual menu definitions for RF1000, RF2000, RF2000v2 and X44; do not weaken the existing behavior assertions.

## Shared surfaces

The open GPIO branches alter accessory pin conditions in UiMenu.h, LCD/key operations in Ui.cpp, and host fixture pin bindings; the EEPROM branch alters the host fixture mesh slot owner. This candidate touches the count/definition and related fixture portions only. Resolve any shared-file context before integration; keep the new GPIO and EEPROM owners. The formatter extraction end marker no longer depends on the unrelated key macros retired by #160. All exact-image qualification obligations survive.
