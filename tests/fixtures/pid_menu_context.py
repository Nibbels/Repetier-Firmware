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
    records += section(menu, "#define UI_PID_HEATER_MENU(", "#undef UI_PID_HEATER_MENU") + "#undef UI_PID_HEATER_MENU\n"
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
