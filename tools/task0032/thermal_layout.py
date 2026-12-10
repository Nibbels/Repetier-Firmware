"""Reviewed ATmega2560 heater and tool layouts; verify actual ELF DWARF.

TemperatureController stores one immutable PWM/ADC index and no per-instance
decouple interval or print-pause restore state. The offsets are independent expected constants, not
inferred from arbitrary candidate symbols. Historical layouts stay in Git.
"""
TEMPERATURE_CONTROLLER = (65, {
    'pwmIndex':0, 'sensorType':1, 'heaterCutoffC':2, 'currentTemperature':4,
    'currentTemperatureC':6, 'targetTemperatureC':10, 'lastTemperatureUpdate':14,
    'tempIState':18, 'pidDriveMax':22, 'pidDriveMin':23,
    'pidPGain':24, 'pidIGain':28, 'pidDGain':32, 'pidMax':36,
    'tempIStateLimitMax':37, 'tempIStateLimitMin':41, 'pidHistoryValid':45,
    'previousTemperature':46, 'filteredSlope':50, 'flags':54,
    'lastDecoupleTest':55, 'lastDecoupleTemp':59,
    'tunedSensorType':63, 'tunedPowerLimit':64,
})
EXTRUDER = (94, {'id':0, 'offsetMM':1, 'stepsPerMM':9, 'maxFeedrate':13,
                 'maxAcceleration':17, 'maxEJerk':21, 'advanceL':25, 'tempControl':29})
HEATER_SIZE, HEATER = TEMPERATURE_CONTROLLER
TUNE_START = HEATER['tunedSensorType']
TUNE_END = HEATER['tunedPowerLimit'] + 1
assert TUNE_END == HEATER_SIZE and TUNE_END - TUNE_START == 2
