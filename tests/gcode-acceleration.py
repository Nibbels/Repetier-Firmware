"""Check factory acceleration bounds and replay M201/M202 against expected settings."""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

fw = Path(__file__).resolve().parents[1] / "Repetier"
motion = (fw / "GCodeMotion.cpp").read_text()
handler = motion[motion.index("void Printer::setAccelerationFromGCode("):].split("\n}", 1)[0] + "\n}"
dispatch = (fw / "GCodeCommands.cpp").read_text()
cases = dispatch[dispatch.index("    case 201:"):dispatch.index("    case 220:")]
clamp = next(line for line in (fw / "HAL.h").read_text().splitlines() if line.startswith("#define constrain("))
compile_flags = [os.environ.get("CXX", "c++"), "-std=c++11", "-Wall", "-Wextra", "-Werror",
                 "-DMOTHERBOARD=DEVICE_TYPE_RF1000", "-I", str(fw)]


def check_factory_acceleration_limits(build):
    config = (fw / "Configuration.h").read_text()
    command = [*compile_flags, "-iquote", str(build), "-fsyntax-only", "-x", "c++", "-"]
    for axis, minimum, interior, maximum in (("X", 100, 1500, 6000), ("Y", 100, 1500, 6000), ("Z", 5, 50, 100)):
        for move, prefix in (("print", "MAX"), ("travel", "MAX_TRAVEL")):
            setting = f"{prefix}_ACCELERATION_UNITS_PER_SQ_SECOND_{axis}"
            for value in (minimum - 1, minimum, interior, maximum, maximum + 1):
                variant, count = re.subn(rf"^constexpr int {setting}\b[^\n]*",
                                         f"constexpr int {setting}{{{value}}};", config, flags=re.MULTILINE)
                assert count == 1, setting
                (build / "Configuration.h").write_text(variant)
                result = subprocess.run(command, input='#include "Configuration.h"\n',
                                        text=True, capture_output=True)
                valid = minimum <= value <= maximum
                assert (result.returncode == 0) == valid, (setting, value, result.stderr)
                if not valid:
                    assert f"{axis} {move} acceleration must be within" in result.stderr, result.stderr


fixture = r'''
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstring>
#include "GCode.h"
#include "Constants.h"
#include "Configuration.h"
#include "MotionNumericDomain.h"
#define PSTR(s) s

class GCodeInput {
public:
    static void setAxes(GCode& command, unsigned mask) { command.params = 2 | (mask << 3); }
};
namespace Com {
    const char* error;
    void printErrorFLN(const char* msg) { error = msg; }
}
using Limits = std::array<float, 4>;
namespace Printer {
    float maxAccelerationMMPerSquareSecond_[4], maxTravelAccelerationMMPerSquareSecond_[4];
    unsigned refreshes;
    float stepsPerMm(unsigned axis) { assert(axis == E_AXIS); return 100.0f; }
    void updateDerivedParameter() { ++refreshes; }
    void setAccelerationFromGCode(GCode*);
}
#include "owner.inc"
void dispatch(GCode* com) {
    switch (com->M) {
#include "dispatch.inc"
    default: assert(false);
    }
}

int main() {
    for (int code : {201, 202}) {
        for (unsigned mask = 0; mask < 16; ++mask) {
            // Each rejected late argument must also leave every earlier axis unchanged.
            const Limits nominal{{-10, 9999, 50, 23}};
            const Limits bounded{{ACCELERATION_MIN_XY, ACCELERATION_MAX_XY, 50, 23}};
            const Limits invalid{{NAN, INFINITY, -INFINITY, 0.1f}};
            for (int badAxis = -1; badAxis <= E_AXIS; ++badAxis) {
                Limits input = nominal;
                if (badAxis >= 0) input[badAxis] = invalid[badAxis];
                GCode command{};
                command.M = code;
                GCodeInput::setAxes(command, mask);
                command.X = input[0]; command.Y = input[1];
                command.Z = input[2]; command.E = input[3];
                float* print = Printer::maxAccelerationMMPerSquareSecond_;
                float* travel = Printer::maxTravelAccelerationMMPerSquareSecond_;
                std::fill_n(print, 4, 17); std::fill_n(travel, 4, 19);
                Com::error = nullptr;
                Printer::refreshes = 0;
                dispatch(&command);
                const bool accepted = badAxis < 0 || !(mask & (1u << badAxis));
                for (int axis = 0; axis < 4; ++axis) {
                    const bool written = accepted && (mask & (1u << axis));
                    assert(print[axis] == (written && code == 201 ? bounded[axis] : 17));
                    assert(travel[axis] == (written && code == 202 ? bounded[axis] : 19));
                }
                assert(Printer::refreshes == unsigned(accepted));
                assert((Com::error == nullptr) == accepted);
                if (!accepted) {
                    assert(!strcmp(Com::error, code == 201 ? "M201: invalid acceleration" : "M202: invalid acceleration"));
                }
            }
        }
    }
}
'''

with TemporaryDirectory(prefix="rfx-gcode-acceleration-") as directory:
    build = Path(directory)
    (build / "owner.inc").write_text(clamp + "\n" + handler)
    (build / "dispatch.inc").write_text(cases)
    (build / "replay.cpp").write_text(fixture)
    executable = build / "replay"
    subprocess.run([*compile_flags, "-O2", str(build / "replay.cpp"), "-o", str(executable)], check=True)
    subprocess.run([str(executable)], check=True)
    check_factory_acceleration_limits(build)
