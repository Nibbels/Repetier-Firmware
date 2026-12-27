// RF2000-X44 host-only round trip for solo_mesh_fixture.py.
// Use the firmware grid, interpolation and storage codecs. Only the EEPROM
// backend and Printer's factory scale accessor are supplied by the test.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include "BedCompensation.h"
#include "BedMesh.h"
using byte = uint8_t;
#include "ScanGeometry.h"

static_assert(NUM_EXTRUDER == 1 && MOTHERBOARD == DEVICE_TYPE_RF2000, "Solo");
static_assert(COMPENSATION_MESH_MAX_X == 12 && COMPENSATION_MESH_MAX_Y == 12, "grid");
static_assert(XYAXIS_STEPS_PER_MM == 152.38f && ZAXIS_STEPS_PER_MM == 1280.f, "scale");
struct Printer {
    static float stepsPerMm(uint8_t axis) {
        return axis == Z_AXIS ? ZAXIS_STEPS_PER_MM : XYAXIS_STEPS_PER_MM;
    }
};
#include "BedMeshState.h"
#include "BedMeshInterpolation.h"
#include "mesh_reset.inc"
#include "BedMeshProfileGrid.h"

using namespace BedMeshProfile;
struct Device {
    uint8_t bytes[32768];
    bool read(uint16_t address, uint8_t* dest, uint8_t count) {
        assert(count && count <= 64 && address + count <= 32768);
        memcpy(dest, bytes + address, count);
        return true;
    }
    bool writePage(uint16_t address, const uint8_t* src, uint8_t count) {
        assert(count && address + count <= 32768 && (address & 63) + count <= 64);
        memcpy(bytes + address, src, count);
        return true;
    }
};

static Result load(Device& data, WorkingBedMesh& mesh, Verified& saved) {
    Store<Device> store(data);
    uint8_t slot = 0;
    auto status = store.readSelector(slot);
    if (status != Result::Ok) return status;
    assert(slot == 1);
    status = mesh.readVerifiedProfile(store, slot, saved);
    assert(!mesh.available());
    if (status == Result::Ok) mesh.publishVerifiedGeometry(slot);
    return status;
}

int main() {
    Device data;
    assert(fread(data.bytes, 1, sizeof data.bytes, stdin) == sizeof data.bytes);
    WorkingBedMesh mesh{};
    Verified saved{};
    assert(load(data, mesh, saved) == Result::Ok);
    assert(mesh.available() && mesh.format() == 10 && mesh.activeSlot() == 1);
    assert(mesh.highestZSteps() == 0 && mesh.lowestZSteps() == -24);
    assert(mesh.maxIndex(X_AXIS) == 11 && mesh.maxIndex(Y_AXIS) == 11);
    assert(!saved.header.offset.manualMicrometers && !saved.header.offset.referenceFine);
    assert(mesh.entry(1, 2) == -1 && mesh.entry(2, 1) == -8);
    for (int x = 1; x <= 11; ++x) {
        assert(mesh.entry(x, 0) == heatBedScanXStartMm + heatBedScanStepMm * (x - 1));
        for (int y = 1; y <= 11; ++y) {
            assert(mesh.entry(0, y) == heatBedScanYStartMm + heatBedScanStepMm * (y - 1));
            const int sx = int(mesh.entry(x, 0) * 152.38f), sy = int(mesh.entry(0, y) * 152.38f);
            assert(mesh.shapeCorrectionAt(sx, sy) == mesh.entry(x, y));
        }
    }
    // Probe the front edge over each X motor step. AVR rounds support
    // positions toward zero. It also truncates the signed interpolation.
    for (int x = 0; x <= 8380; ++x) {
        const int shape = x <= 2285 ? 0 : x <= 5333 ? -(8 * (x - 2285) / 3048)
                                                 : -8 + 8 * (x - 5333) / 3047;
        assert(mesh.shapeCorrectionAt(x, 0) == shape);
        assert(mesh.shapeCorrectionAt(x, 4571) == shape);
    }
    Device virgin;
    memset(virgin.bytes, 0xff, sizeof virgin.bytes);
    Store<Device> writer(virgin);
    Verified copy{};
    assert(writer.save(saved.header, mesh, copy) && writer.select(1));
    assert(saved.payloadCrc == copy.payloadCrc);
    assert(!memcmp(data.bytes, virgin.bytes, sizeof data.bytes));

    int n = 0;
    for (int a = 0; a < 32768; ++a) {
        if (!((a >= 0x7c00 && a < 0x7c08) || (a >= 0x4600 && a < 0x4612) ||
              (a >= 0x4640 && a < 0x475e))) continue;
        for (int mask = 1; mask < 256; mask *= 2) {
            data.bytes[a] ^= mask;
            WorkingBedMesh check{};
            assert(load(data, check, saved) == Result::Invalid && !check.available());
            data.bytes[a] ^= mask;
            ++n;
        }
    }
    assert(n == (8 + 18 + 286) * 8);
    for (int k = 0; k < 4; ++k) {
        assert(fread(data.bytes, 1, sizeof data.bytes, stdin) == sizeof data.bytes);
        WorkingBedMesh check{};
        uint32_t crc = crcStart;
        for (int i = 0; i < 286; ++i) crc = appendCrc(crc, data.bytes + 0x4640 + i, 1);
        uint8_t header[18];
        memcpy(header, data.bytes + 0x4600, 18);
        assert(verify(header, 1, crc, saved.header));
        assert(load(data, check, saved) == Result::Invalid && !check.available());
    }
    assert(getchar() == EOF && !ferror(stdin));
    printf("RF2000-X44: 32768 B round trip, 121 supports, 8381 X positions at two Y values, "
           "%d bit changes and four CRC-valid invalid grids rejected\n", n);
}
