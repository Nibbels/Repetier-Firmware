#!/usr/bin/env python3
"""Replay the actual conversion code, with a host ADC/flash adapter.

Frozen transcript hashes from target 1b0dcee6c12fd6264caf29f75673960130483be2.
Every uint8 sensor ID and every 12-bit sample is tested for both board
calibrations, using both the diagnostic and standard ticket read paths.
This tests conversion and the range predicate, not lease grant or shutdown.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

GOLDEN = {
    "RF1000": "2fe65dbd5e680f0235a484cad5c511c2d17ccdbf830ff2092477ef4cf4a187ed",
    "RF2000": "793c4a4d06bac3ca88142ada1ff373c342f7fdf95e9bcece272d77b96df8ac6e",
}

HARNESS = r'''
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include "ThermalEmergency.h"
#define PROGMEM
// Only historical --firmware inputs use the retired header macro.
#ifdef CELSIUS_EXTRA_BITS
#define TEMP_INT_TO_FLOAT(t) ((float)(t) / (float)(1 << CELSIUS_EXTRA_BITS))
#endif
// AVR reads 16-bit words from flash, and the flash table pointers are 16-bit.
// The host retains native pointer width but preserves signed 16-bit table data.
static_assert(sizeof(short) == 2 && sizeof(float) == 4, "host widths");
static uint8_t pgm_read_byte(const uint8_t* p) { return *p; }
static inline float pgm_read_float(const float* p) { return *p; }
static int16_t pgm_read_word(const int16_t* p) { return *p; }
template<class T> static const T* pgm_read_word(const T* const* p) { return *p; }
static unsigned reads, ticketReads;
static uint16_t sample;
static bool fresh = true;
struct HAL {
    static bool temperatureAdcSample(uint8_t index, uint16_t& value, uint32_t* publishedAt=nullptr) {
        assert(index == 2); ++reads; value = sample;
        if(fresh && publishedAt)*publishedAt=123;
        return fresh;
    }
    struct HeaterSample {
        bool read(uint8_t index, uint16_t& value, uint32_t* publishedAt) {
            ++ticketReads;
            return HAL::temperatureAdcSample(index, value, publishedAt);
        }
    };
};
struct TemperatureController {
    uint8_t sensorType, sampleIndex;
    uint8_t adcIndex() const { return sampleIndex; }
    int16_t currentTemperature;
    float currentTemperatureC;
#ifdef CHECK_REPEATED_CONVERSION
    bool updateCurrentTemperature(HAL::HeaterSample* = nullptr, ThermalEmergency::SensorObservation* = nullptr, bool = false);
#else
    bool updateCurrentTemperature(HAL::HeaterSample* = nullptr, ThermalEmergency::SensorObservation* = nullptr);
#endif
};
#ifdef X35_ADC_CHANNEL
constexpr uint8_t ChamberAdcIndex = 2;
#endif
#include "conversion.inc"
static void emit(uint32_t v, unsigned bytes) {
    for (unsigned i = 0; i < bytes; ++i) std::putchar((v >> (8*i)) & 255);
}
int main() {
#ifdef CHECK_CURVE_ORDER
    // The binary search requires strictly increasing raw ADC knots.
    // Probe all curves, including values never reached by this ADC.
    for (const auto& curve : curves) {
        assert(curve.rowCount >= 2);
        for (unsigned i=1; i<curve.rowCount; ++i) {
            const int x=curve.points[i-1][0], next=curve.points[i][0];
            const int dy=curve.points[i][1]-curve.points[i-1][1];
            // AVR int is 16 bits. Exercise the exact selected interval,
            // including the first segment's lower extrapolation.
            assert(x < next && next-x <= INT16_MAX);
            assert(INT16_MIN <= dy && dy <= INT16_MAX);
            const int first = i==1 ? 0 : (x>0 ? x : 0);
            for (int adc=first; adc<next && adc<4096; ++adc) {
                const int dx=adc-x;
                assert(INT16_MIN <= dx && dx <= INT16_MAX);
                const int64_t product=int64_t(dx)*dy;
                assert(product >= -(1L<<24) && product <= (1L<<24));
                assert(float(product)==float(dx)*float(dy));
            }
        }
    }
#endif
    for (unsigned type = 0; type < 256; ++type) {
        const bool ntc = (type >= 1 && type <= 4) || (type >= 8 && type <= 14);
        const bool analog = ntc || type == 53 || type == 60 || type == 100;
        assert(TemperatureSensors::isSupported(uint8_t(type)) == (analog || type == 0));
        for (unsigned raw = 0; raw < 4096; ++raw) {
            sample = raw; reads = ticketReads = 0;
            TemperatureController c{uint8_t(type), 2, -123, -999.0f};
            ThermalEmergency::SensorObservation observation;
            const bool supported = c.updateCurrentTemperature(nullptr, &observation);
            assert(observation.rawKnown==analog);
            if(analog)assert(observation.publishedAt==123 && observation.raw==raw);
            assert(supported == ((analog && raw > 0 && raw < 4092) || type == 0));
            assert(reads == unsigned(analog) && ticketReads == 0);
            TemperatureController measured{uint8_t(type), 2, -123, -999.0f};
            HAL::HeaterSample ticket;
            ThermalEmergency::SensorObservation measuredObservation;
            assert(measured.updateCurrentTemperature(&ticket, &measuredObservation) == supported);
            assert(reads == 2 * unsigned(analog) && ticketReads == unsigned(analog));
            assert(measured.currentTemperature == c.currentTemperature);
            assert(measured.currentTemperatureC == c.currentTemperatureC);
            assert(measuredObservation.rawKnown == observation.rawKnown);
            assert(measuredObservation.raw == observation.raw);
            assert(measuredObservation.publishedAt == observation.publishedAt);
            assert(measuredObservation.invalidCause == observation.invalidCause);
#ifdef CHECK_REPEATED_CONVERSION
            if (analog) {
                const float expected = c.currentTemperatureC;
                measuredObservation = {};
                assert(measured.updateCurrentTemperature(&ticket, &measuredObservation, true) == supported);
                assert(reads == 3 && ticketReads == 2 && measuredObservation.raw == raw);
                assert(measuredObservation.rawKnown && measuredObservation.publishedAt == 123);
                assert(!std::memcmp(&expected, &measured.currentTemperatureC, sizeof(float)));
                fresh = false;
                assert(!measured.updateCurrentTemperature(&ticket, &measuredObservation, true));
                assert(!measuredObservation.rawKnown && reads == 4 && ticketReads == 3);
                fresh = true;
                sample = (raw + 1) % 4096;
                TemperatureController changed = c;
                const bool accepted = changed.updateCurrentTemperature();
                assert(measured.updateCurrentTemperature(&ticket, &measuredObservation, true) == accepted);
                assert(measured.currentTemperature == sample);
                assert(!std::memcmp(&changed.currentTemperatureC, &measured.currentTemperatureC, sizeof(float)));
                sample = raw;
            }
#endif
            assert(c.currentTemperature == (analog ? int(raw) : type == 0 ? 25 : 4095));
            assert(std::isfinite(c.currentTemperatureC));
            if (!analog && type != 0) assert(c.currentTemperatureC == MAX_DEFECT_TEMPERATURE + 1.0f);
            if (type == 0) assert(c.currentTemperatureC == 25.0f);
            const bool outsideRange = c.currentTemperatureC < MIN_DEFECT_TEMPERATURE ||
                                      c.currentTemperatureC > MAX_DEFECT_TEMPERATURE;
            uint32_t bits; std::memcpy(&bits, &c.currentTemperatureC, 4);
            emit(uint16_t(c.currentTemperature), 2); emit(bits, 4);
            // Retain the old supported-type bit in the conversion-only golden transcript.
            // Rail authorization is separately asserted above.
            emit(analog || type == 0, 1); emit(outsideRange, 1);
        }
    }
#ifdef X35_ADC_CHANNEL
    // X35 remains diagnostic-only, including stale and saturated ADC values.
    // Compare every ADC code against the original controller reading path.
    for (unsigned f=0; f<2; ++f) {
        fresh = f != 0;
        for (unsigned raw=0; raw<4096; ++raw) {
            sample=raw; reads=ticketReads=0;
            TemperatureController reference{RESERVE_ANALOG_SENSOR_TYPE, ChamberAdcIndex, -123, -999.f};
            reference.updateCurrentTemperature();
            const float expected=reference.currentTemperatureC;
            float actual=-9999.0f;
            const bool reported=readOptionalSensorTemperature(actual);
            assert(reported==(fresh && raw>0 && raw<4092));
            if (reported) assert(std::memcmp(&actual,&expected,sizeof(float))==0);
            else assert(actual==-9999.0f);
            assert(reads==2 && ticketReads==0);
        }
    }
#endif
    // Stale ADC samples may be converted for diagnostics but never authorize heat.
    // The shared acquisition path must keep this contract for every measuring ID.
    fresh = false;
    for (unsigned type=1; type<256; ++type) {
        const bool ntc = (type >= 1 && type <= 4) || (type >= 8 && type <= 14);
        if (!ntc && type != 53 && type != 60 && type != 100) continue;
        for (unsigned raw=0; raw<4096; ++raw) {
            sample=raw;
            for (unsigned route=0; route<2; ++route) {
                TemperatureController c{uint8_t(type), 2, -123, -999.0f};
                HAL::HeaterSample ticket;
                ThermalEmergency::SensorObservation observation;
                reads=ticketReads=0;
                assert(!c.updateCurrentTemperature(route ? &ticket : nullptr, &observation));
                assert(reads==1 && ticketReads==route);
                assert(c.currentTemperature==int(raw));
                assert(!observation.rawKnown && observation.invalidCause==ThermalEmergency::Cause::StaleSample);
            }
        }
    }
}
'''


def macro(text, name):
    return re.search(r"^#define " + name + r"\s+([^\n]+)", text, re.M)[1].strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--firmware", type=Path, default=Path(__file__).resolve().parents[1] / "Repetier")
    parser.add_argument("--capture", action="store_true", help="print transcript hashes without checking (baseline capture only)")
    args = parser.parse_args()
    fw = args.firmware
    source = (fw / "TemperatureSensors.cpp").read_text()
    source = source[source.index('#include "Repetier.h"') + len('#include "Repetier.h"'):]
    legacy_scale = "TEMP_INT_TO_FLOAT(" in source
    # Current-tree audit, not a requirement on archived --firmware snapshots.
    if not legacy_scale and (fw.parent / ".git").exists():
        names = ("CELSIUS_EXTRA_BITS", "TEMP_INT_TO_FLOAT", "TEMP_FLOAT_TO_INT")
        result = subprocess.run(["git", "grep", "-n", "-I", "-w",
                                 *[arg for name in names for arg in ("-e", name)],
                                 "--", "Repetier", "tests", "tools", "research", ".github"],
                                cwd=fw.parent, text=True, capture_output=True)
        assert result.returncode in (0, 1), result.stderr
        print("Retired temperature scale token inventory (including historical fixtures):\n" + result.stdout, flush=True)
        assert not any(line.startswith("Repetier/") for line in result.stdout.splitlines())
    with TemporaryDirectory(prefix="rfx-temp-sensors-") as tmp:
        work = Path(tmp)
        (work / "conversion.inc").write_text(source)
        (work / "replay.cpp").write_text(HARNESS)
        for board, expected in GOLDEN.items():
            profile = (fw / (board + ".h")).read_text()
            # Historical --firmware inputs predate the common defaults header.
            shared = fw / "RFx000Defaults.h"
            common = shared.read_text() if shared.is_file() else profile
            defines = {"SENSOR_TEMPERATURE_OFFSETS_C": macro(profile, "SENSOR_TEMPERATURE_OFFSETS_C")}
            defines.update({name: macro(common, name) for name in (
                "MIN_DEFECT_TEMPERATURE", "MAX_DEFECT_TEMPERATURE")})
            if fw.resolve() == Path(__file__).resolve().parents[1] / 'Repetier':
                defines["CHECK_CURVE_ORDER"] = "1"
            if "bool sameSensor" in source:
                defines["CHECK_REPEATED_CONVERSION"] = "1"
            if legacy_scale:
                defines["CELSIUS_EXTRA_BITS"] = macro((fw / "Extruder.h").read_text(), "CELSIUS_EXTRA_BITS")
                assert defines["CELSIUS_EXTRA_BITS"] == "3"
            if board == "RF2000":
                defines["X35_ADC_CHANNEL"] = "12"
                defines["RESERVE_ANALOG_SENSOR_TYPE"] = macro(profile,"RESERVE_ANALOG_SENSOR_TYPE")
            exe = work / "replay"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-ffp-contract=off",
                            "-Wall", "-Wextra", "-Werror",
                            *[f"-D{k}={v}" for k,v in defines.items()],
                            "-I", str(fw), str(work / "replay.cpp"), "-o", str(exe)], check=True)
            output = subprocess.check_output([str(exe)], timeout=20)
            assert len(output) == 256 * 4096 * 8
            digest = hashlib.sha256(output).hexdigest()
            print(f"{board}: 1048576 conversions per read path plus stale checks, SHA256 {digest}", flush=True)
            if not args.capture:
                assert digest == expected, (board, expected, digest)


if __name__ == "__main__":
    main()
