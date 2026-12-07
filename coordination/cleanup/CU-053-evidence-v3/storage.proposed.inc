// Proposed System payload snippets; no generic host or session rewrite.
struct TimeoutPayload { uint8_t motor, heat; };
static TimeoutPayload captureTimeouts() {
    return {Printer::inactivity.motorPreference(), Printer::inactivity.heatPreference()};
}
static bool restoreTimeouts(TimeoutPayload p) {
    return Printer::inactivity.restorePreferences(p.motor, p.heat);
}
// Adapt to actual EEPROM runtime's patchAndPublish guard; only the chosen
// field may publish. Modeled persistence below is not actual EEPROM proof.
static bool storeIdleTimeout(bool motor, uint32_t quanta) {
    if (!MachineInactivity::validQuanta(quanta) || Printer::blockAll || Printer::printJob.emergencyLocked()) return false;
    if (quanta == (motor ? Printer::inactivity.motorPreference() : Printer::inactivity.heatPreference())) return true;
    if (!persistTimeoutByte(motor, uint8_t(quanta)) || Printer::blockAll || Printer::printJob.emergencyLocked()) return false;
    return motor ? Printer::inactivity.setMotorPreference(quanta) : Printer::inactivity.setHeatPreference(quanta);
}
