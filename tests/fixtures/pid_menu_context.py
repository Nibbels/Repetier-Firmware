"""Extract the actual PID menu IDs and resolver for focused host fixtures.

The complete delivered menu graph and real navigation are exercised separately
by ui-workflows.py. These fixtures only replace the row-entry storage, which
is never read by the resolver.
"""
def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start + len(first))]


def resolver_source(fw):
    return section((fw / "Ui.cpp").read_text(),
                   "uint8_t UIDisplay::pidMenuHeater() const",
                   "void UIDisplay::pushMenu(")


def autotune_style_fragments(fw):
    """Keep actual menu-to-profile policy in the two focused UI fixtures."""
    header = (fw / "Extruder.h").read_text()
    control = (fw / "TemperatureControl.cpp").read_text()
    return (section(header, "    enum class AutotuneStyle :", "    static bool autotuneProfileAllowed("),
            section(control, "void TemperatureController::autotunePID(AutotuneStyle style)",
                    "void TemperatureController::autotunePID(float"))


def menu_records(fw):
    header = (fw / "Ui.h").read_text()
    # Only the near-Flash link payload is widened on the native host.
    return section(header, "enum class MenuPageKind", "constexpr int UI_FLAG_SLOW_ACTION_RUNNING").replace("unsigned int action;", "uintptr_t action;")


def fixture_records(fw, include_layout=True):
    menu = (fw / "UiMenu.h").read_text()
    records = ""
    if include_layout:
        records += menu_records(fw)
        records += section(menu, "template<typename Entry, size_t Count>", "#define UI_TEXT4(")
    records += "const uint8_t ui_menu_pid_choose_entries[] = {0};\n"
    records += "const uint8_t ui_menu_pid_bed_entries[] = {0};\n"
    heaters = section(menu, "#define UI_PID_HEATER_MENU(", "#undef UI_PID_HEATER_MENU")
    # The Bed page adds its limit edit to the common six PID records. This
    # focused resolver never reads the row storage; preserve the real heater
    # id/record while using the same dummy-row boundary as the hotends.
    bed_rows = next(line for line in heaters.splitlines()
                    if line.startswith("const UIMenuEntry* const ui_menu_pid_bed_entries[]"))
    heaters = heaters.replace(bed_rows + "\n", "")
    records += heaters + "#undef UI_PID_HEATER_MENU\n"
    records += r"""
static UIMenu fixtureUnrelatedMenu = {MenuPageKind::Submenu, 0, 1, nullptr};
static UIMenu fixtureInvalidPidMenu = {MenuPageKind::Submenu, NUM_TEMPERATURE_LOOPS + 1, 1, nullptr};
static UIMenu fixturePidActionMenu = {MenuPageKind::Modification, 1, 1, nullptr}; // Action ID deliberately overlaps heater ID.
inline UIMenu* fixturePidMenu(unsigned heater) {
    if (heater == 0) return &ui_menu_pid_ext0;
#if NUM_EXTRUDER > 1
    if (heater == 1) return &ui_menu_pid_ext1;
#endif
    if (heater == NUM_EXTRUDER) return &ui_menu_pid_bed;
    return &fixtureInvalidPidMenu;
}
"""
    return records
