#include <cassert>
#include <cstdint>
#include <cstring>
#include "TwiTransfer.h"
#include "BedCompensation.h"
#include "BedMatrix.h"
#include "Eeprom.h"
#include "ExtrusionCompensation.h"
#include "PrintLayers.h"
#include "ScanSettings.h"
#include "ZOffset.h"
#include <random>
#include <cmath>

using byte = uint8_t;
enum { X_AXIS, Y_AXIS, Z_AXIS };
enum { COMPENSATION_MATRIX_MAX_X = 6, COMPENSATION_MATRIX_MAX_Y = 5 };
enum { EEPROM_FORMAT = 8, EEPROM_DELAY = 10, I2C_ADDRESS_EXTERNAL_EEPROM = 0x50 };
enum { EEPROM_OFFSET_HEADER_FORMAT = 0, EEPROM_OFFSET_SECTOR_FORMAT = 0,
       EEPROM_OFFSET_DIMENSION_X = 2, EEPROM_OFFSET_DIMENSION_Y = 4,
       EEPROM_OFFSET_MICRO_STEPS = 6, EEPROM_OFFSET_MATRIX_START = 28,
       EEPROM_OFFSET_ACTIVE_HEAT_BED_Z_MATRIX = 4, EEPROM_MAX_HEAT_BED_SECTORS = 9 };
#define PSTR(text) text

short g_ZCompensationMatrix[COMPENSATION_MATRIX_MAX_X][COMPENSATION_MATRIX_MAX_Y];
uint8_t g_uZMatrixMax[2];
bool g_ZMatrixChangedInRam;
long g_offsetZCompensationSteps;
short g_ZCompensationMax;
char g_nActiveHeatBed = 1;

constexpr unsigned int EEPROM_SECTOR_SIZE = 128;
constexpr unsigned int sector = EEPROM_SECTOR_SIZE;
constexpr unsigned int payload = sector + EEPROM_OFFSET_MATRIX_START;
uint8_t eeprom[(EEPROM_MAX_HEAT_BED_SECTORS+1)*EEPROM_SECTOR_SIZE]{};
unsigned address = 0;
int readFailure = -1;
int writeFailure = -1;
unsigned payloadReads = 0;
unsigned progressCalls = 0;
void matrixProgress() { ++progressCalls; assert(payloadReads == progressCalls * 2); }
unsigned writes = 0;
bool writeProtected = false;
bool scanning = false;
int32_t savedManualOffset = 0;
unsigned offsetSaveAttempts = 0;
bool offsetSaveFails = false;

namespace HAL {
uint32_t timeInMilliseconds() { return 0; }
void delayMilliseconds(unsigned int) {}
}
namespace Printer {
ZOffset zOffset;
float axisLengthMM[3] = {50, 40, 200};
float axisStepsPerMM[3] = {100, 100, 100};
float stepsPerMm(uint8_t axis) { return axisStepsPerMM[axis]; }
float mmPerStep(uint8_t axis) { return 1.0f / stepsPerMm(axis); }
float axisLengthMm(uint8_t axis) { return axisLengthMM[axis]; }
void setAxisLengthMm(uint8_t axis, float value) { axisLengthMM[axis] = value; }

bool debugErrors() { return true; }
bool debugInfo() { return false; }
void disableCMPnow(bool wait) { assert(wait); }
}
namespace Com {
constexpr const char* tError = "error";
template<typename... T> void printF(T...) {}
template<typename... T> void printFLN(T...) {}
void printSharpLine() {}
}
enum { Processing };
namespace GCodeInput {
void keepAlive(int state) { assert(state == Processing); }
}
namespace Drv8711 { uint8_t microstepMode(uint8_t) { return 5; } }
unsigned short drv8711ModeValue_2_MicroSteps(uint8_t mode) { return 1 << mode; }
static void determineCompensationOffsetZ();
bool isAnyScanRunning() { return scanning; }

void TwiTransfer::finishActive() {}

bool TwiTransfer::write(uint8_t device, const uint8_t* bytes, uint8_t length, uint32_t) {
    assert(device == I2C_ADDRESS_EXTERNAL_EEPROM && (length == 2 || length == 3));
    address = (unsigned(bytes[0]) << 8) | bytes[1];
    assert(address < sizeof(eeprom));
    state_ = State::Done;
    if (length == 3) {
        ++writes;
        if (int(address) == writeFailure)
            state_ = State::Error;
        else if (!writeProtected)
            eeprom[address] = bytes[2];
    }
    return true;
}

bool TwiTransfer::read(uint8_t device, uint8_t length, uint32_t) {
    assert(device == I2C_ADDRESS_EXTERNAL_EEPROM && length == 1);
    if (address >= payload)
        ++payloadReads;
    state_ = int(address) == readFailure ? State::Error : State::Done;
    bytes_[0] = eeprom[address];
    return true;
}

bool TwiTransfer::wait() { return succeeded(); }

long getZMatrixDepth_CurrentXY();
void prepareZCompensation() { assert(false && "unexpected reload in diagnostic replay"); }
static char loadCompensationMatrix(unsigned int, void (*progress)() = nullptr);

struct GCode {
    float Z;
    int32_t S;
    bool transfer;
    bool hasR() const { return false; }
    bool hasE() const { return false; }
    bool hasZ() const { return transfer; }
    bool hasS() const { return S != 0; }
};

namespace Calibration {
const ScanSettings& probeSettings() {
    static const ScanSettings settings(5.0f);
    return settings;
}
}

bool EEPROM::storeManualZOffset(bool matrixSaved) {
    assert(matrixSaved && eeprom[sector + 1] == EEPROM_FORMAT);
    ++offsetSaveAttempts;
    if (offsetSaveFails)
        return false;
    savedManualOffset = Printer::zOffset.manualMicrometers();
    return true;
}

#include "bed-matrix-firmware.inc"
long getZMatrixDepth_CurrentXY() { return getZMatrixDepth(0, 0); }

void storeWord(unsigned offset, uint16_t value) {
    eeprom[offset] = value >> 8;
    eeprom[offset + 1] = value;
}

void storeMatrix(unsigned lastX, unsigned lastY, unsigned microsteps = 32) {
    storeWord(EEPROM_OFFSET_HEADER_FORMAT, EEPROM_FORMAT);
    storeWord(sector + EEPROM_OFFSET_SECTOR_FORMAT, EEPROM_FORMAT);
    storeWord(sector + EEPROM_OFFSET_DIMENSION_X, lastX);
    storeWord(sector + EEPROM_OFFSET_DIMENSION_Y, lastY);
    storeWord(sector + EEPROM_OFFSET_MICRO_STEPS, microsteps);
    unsigned offset = payload;
    for (unsigned x = 0; x <= lastX; ++x) {
        for (unsigned y = 0; y <= lastY; ++y) {
            int16_t value;
            if (!x && !y)
                value = EEPROM_FORMAT;
            else if (!y)
                value = 10 * x;
            else if (!x)
                value = 10 * y;
            else
                value = 9 - 6 * int(x) - 4 * int(y);
            storeWord(offset, value);
            offset += 2;
        }
    }
    payloadReads = 0;
}

static void wideGeometry() {
    using namespace BedCompensation;
    static_assert(PrintLayers::fadeMultiplier == 20, "fixed automatic fade");
    const int32_t top=32767, bottom=-32768;
    const int32_t start=65535, end=start+20*(top-bottom);
    constexpr int32_t maxRatioUnits=419430;
    const auto reader=[&] { return bottom; };
    // These are actual formerly overflowing signed32 products, not a
    // widened host long accidentally hiding the AVR defect.
    Geometry g{start+1,start,end,1,INT32_MAX,top};
    auto r=calculate(g,reader);
    assert(r.zCorrectionSteps==bottom+1);
    assert(ExtrusionCompensation::prepareRatio(r.extraExtrusionPerStep)<=maxRatioUnits);
    g={end,start,end,-INT32_MAX,INT32_MAX,top};
    r=calculate(g,reader);
    assert(r.zCorrectionSteps==top);
    assert(ExtrusionCompensation::prepareRatio(r.extraExtrusionPerStep)<=maxRatioUnits);
    assert(ExtrusionCompensation::prepareRatio(crossingRatio(65535,1310700,UINT32_MAX,UINT32_MAX))==maxRatioUnits);
    assert(scaledDelta(-65535,65535,65535)==-65535);
    assert(scaledDelta(-65535,65536,65536)==-65535);
    assert(scaledDelta(65535,UINT32_MAX,UINT32_MAX)==65535);
    // Every nonzero signed16 relief attains the same quantized maximum.
    for (int32_t relief=1; relief<=65535; ++relief)
        assert(ExtrusionCompensation::prepareRatio(extrusionRatio(relief,20*relief))==maxRatioUnits);

    // Exercise actual two-dimensional interpolation at representable
    // large coordinates, not only the isolated arithmetic helper.
    // 65535*125000000 cannot fit signed32 or unsigned32.
    const float savedScale=Printer::axisStepsPerMM[X_AXIS];
    Printer::axisStepsPerMM[X_AXIS]=25000.0f;
    g_uZMatrixMax[X_AXIS]=g_uZMatrixMax[Y_AXIS]=2;
    g_ZCompensationMatrix[1][0]=10000; g_ZCompensationMatrix[2][0]=20000;
    g_ZCompensationMatrix[0][1]=10; g_ZCompensationMatrix[0][2]=20;
    g_ZCompensationMatrix[1][1]=-32768; g_ZCompensationMatrix[2][1]=32767;
    g_ZCompensationMatrix[1][2]=32767; g_ZCompensationMatrix[2][2]=-32768;
    assert(getZMatrixDepth(375000000,1000)==-1);
    assert(getZMatrixDepth(375000000,2000)==0);
    assert(getZMatrixDepth(375000000,1500)==-1);
    assert(getZMatrixDepth(250000000,1500)==-1);
    assert(getZMatrixDepth(500000000,1500)==0);
    Printer::axisStepsPerMM[X_AXIS]=savedScale;
    memset(g_ZCompensationMatrix,0,sizeof(g_ZCompensationMatrix));
    g_uZMatrixMax[X_AXIS]=g_uZMatrixMax[Y_AXIS]=0;
    std::mt19937 rng(320039);
    for(unsigned i=0;i<200000;++i) {
        const int32_t relief=1+int32_t(rng()%65535);
        const int32_t rise=int32_t(rng()%(relief+1));
        const int32_t fade=relief*20;
        const int32_t before=int32_t(rng()%65536);
        const int32_t after=before+fade;
        const int32_t depth=top-rise;
        const uint32_t width=1+uint32_t(rng()%UINT32_MAX);
        const uint32_t distance=uint32_t(rng()%width);
        for(int32_t delta:{rise,-rise}) {
            const int32_t expected=int32_t((int64_t(delta)*distance)/width);
            assert(scaledDelta(delta,distance,width)==expected);
        }
        const int32_t z=before+1+int32_t(rng()%(fade-1));
        const uint32_t layerSpan=1+uint32_t(rng()%UINT32_MAX);
        const uint32_t overlap=uint32_t(rng()%layerSpan)+1;
        const float ratio=crossingRatio(rise,fade,overlap,layerSpan);
        assert(ExtrusionCompensation::prepareRatio(ratio)<=maxRatioUnits);
        const long double exact=static_cast<long double>(rise)*overlap/
                                (static_cast<long double>(fade)*layerSpan);
        assert(std::abs(static_cast<long double>(ratio)-exact)<=1e-8L);
        if(uint64_t(rise)*overlap<=INT32_MAX && uint64_t(fade)*layerSpan<=INT32_MAX)
            assert(ratio==float(int32_t(rise*int32_t(overlap)))/
                          float(int32_t(fade*int32_t(layerSpan))));
        const Geometry mid{z,before,after,before,before+1,top};
        const auto m=calculate(mid,[&]{return depth;});
        const int32_t expected=top+int32_t(int64_t(-rise)*(after-z)/fade);
        assert(m.zCorrectionSteps==expected && depth<=expected && expected<=top);
        assert(ExtrusionCompensation::prepareRatio(m.extraExtrusionPerStep)<=maxRatioUnits);
    }
}

static void saveMatrixOffsetTransfer() {
    storeMatrix(2, 2);
    assert(loadCompensationMatrix(sector) == 0);
    const short storedDepth = g_ZCompensationMatrix[2][2];
    auto& offset = Printer::zOffset;
    savedManualOffset = -150;
    offset.setManualMicrometers(savedManualOffset, Printer::stepsPerMm(Z_AXIS));
    GCode transfer{0.0f, 0, true};
    GCodeCommands::Calibration::adjustBedMatrix(&transfer);
    assert(offset.matrixTransferPending() && offset.manualMicrometers() == 0);
    assert(g_ZCompensationMatrix[2][2] == storedDepth - 15);
    assert(savedManualOffset == -150 && offsetSaveAttempts == 0);

    // Discarding the working matrix restores the original manual offset.
    assert(loadCompensationMatrix(sector) == 0);
    assert(!offset.matrixTransferPending() && offset.manualMicrometers() == -150);
    assert(g_ZCompensationMatrix[2][2] == storedDepth);
    GCodeCommands::Calibration::adjustBedMatrix(&transfer);

    const unsigned beforeWrongSlot = writes;
    assert(!saveCompensationMatrix(sector * 2) && writes == beforeWrongSlot);
    writeFailure = payload + 7;
    assert(!saveActiveBedMatrix());
    assert(savedManualOffset == -150 && offsetSaveAttempts == 0);
    assert(offset.matrixTransferPending() && g_ZMatrixChangedInRam);
    writeFailure = -1;

    // The internal write runs only after the external sector is committed.
    offsetSaveFails = true;
    assert(!saveActiveBedMatrix());
    assert(savedManualOffset == -150 && offsetSaveAttempts == 1);
    assert(offset.matrixTransferPending() && g_ZMatrixChangedInRam);
    offsetSaveFails = false;
    GCode save{0.0f, 1, false};
    GCodeCommands::Calibration::adjustBedMatrix(&save);
    assert(savedManualOffset == 0 && offsetSaveAttempts == 2);
    assert(!offset.matrixTransferPending() && !g_ZMatrixChangedInRam);
    assert(loadCompensationMatrix(sector) == 0);
    assert(g_ZCompensationMatrix[2][2] == storedDepth - 15);
    assert(saveActiveBedMatrix() && offsetSaveAttempts == 2);

    // A transfer with an unrepresentable result leaves both stores alone.
    g_ZCompensationMatrix[2][2] = INT16_MIN;
    offset.setManualMicrometers(-150, Printer::stepsPerMm(Z_AXIS));
    const unsigned beforeRejectedTransfer = writes;
    transfer.S = 1;
    GCodeCommands::Calibration::adjustBedMatrix(&transfer);
    assert(!offset.matrixTransferPending() && offset.manualMicrometers() == -150);
    assert(g_ZCompensationMatrix[2][2] == INT16_MIN && writes == beforeRejectedTransfer);
    assert(savedManualOffset == 0 && offsetSaveAttempts == 2);
    offset.setManualMicrometers(0, Printer::stepsPerMm(Z_AXIS));
}

int main() {
    wideGeometry();
    saveMatrixOffsetTransfer();

    // Reject malformed EEPROM headers before publishing availability.
    // In a 2x2 payload, index (x,y) is x*3+y; headers are signed16 mm.
    storeMatrix(2, 2);
    storeWord(payload + 2 * (2 * 3), 10); // duplicate X
    assert(loadCompensationMatrix(sector) != 0 && !g_ZCompensationMatrix[0][0]);
    storeMatrix(2, 2);
    storeWord(payload + 2 * 2, 9); // descending Y
    assert(loadCompensationMatrix(sector) != 0 && !g_ZCompensationMatrix[0][0]);

    storeMatrix(2, 2);
    storeWord(payload + 2 * (2 * 3), 11);
    Printer::axisStepsPerMM[X_AXIS] = 0.25f; // distinct mm, identical truncated steps
    assert(loadCompensationMatrix(sector) != 0 && !g_ZCompensationMatrix[0][0]);
    Printer::axisStepsPerMM[X_AXIS] = 100.0f;

    // Force exactly +2^31 after binary32 scaling: host long would accept it.
    storeMatrix(2, 2);
    storeWord(payload + 2 * (2 * 3), 16384);
    Printer::axisStepsPerMM[X_AXIS] = 131072.0f;
    assert(loadCompensationMatrix(sector) != 0 && !g_ZCompensationMatrix[0][0]);
    // The negative signed endpoint itself is representable.
    storeWord(payload + 2 * (1 * 3), uint16_t(-16384));
    storeWord(payload + 2 * (2 * 3), 0);
    assert(loadCompensationMatrix(sector) == 0);
    assert(getZMatrixDepth(-2147483647L-1, 1000) == -1);
    // Negative underflow must be rejected before the conversion.
    storeWord(payload + 2 * (1 * 3), uint16_t(-16385));
    assert(loadCompensationMatrix(sector) != 0 && !g_ZCompensationMatrix[0][0]);
    Printer::axisStepsPerMM[X_AXIS] = 100.0f;

    // Final padded-grid acceptance must repeat the same calibrated check.
    storeMatrix(2, 2);
    assert(loadCompensationMatrix(sector) == 0);
    Printer::axisStepsPerMM[X_AXIS] = 0.01f;
    g_ZCompensationMatrix[0][0] = BedMatrix::scanGridMarker;
    assert(prepareCompensationMatrix() != 0 && !g_ZCompensationMatrix[0][0]);
    Printer::axisStepsPerMM[X_AXIS] = 100.0f;

    storeMatrix(COMPENSATION_MATRIX_MAX_X - 1, COMPENSATION_MATRIX_MAX_Y - 1);
    g_ZMatrixChangedInRam = true;
    assert(loadCompensationMatrix(sector, matrixProgress) == 0);
    assert(progressCalls == COMPENSATION_MATRIX_MAX_X * COMPENSATION_MATRIX_MAX_Y);
    assert(g_ZCompensationMatrix[0][0] == EEPROM_FORMAT && g_ZCompensationMatrix[1][1] == -1);
    assert(g_offsetZCompensationSteps == -1 && g_ZCompensationMax == -37 && !g_ZMatrixChangedInRam);
    assert(g_uZMatrixMax[X_AXIS] == COMPENSATION_MATRIX_MAX_X - 1);
    assert(g_uZMatrixMax[Y_AXIS] == COMPENSATION_MATRIX_MAX_Y - 1);
    assert(getZMatrixDepth(0, 0) == -1);
    assert(getZMatrixDepth(1000, 1000) == -1);
    assert(getZMatrixDepth(1500, 1500) == -6);
    assert(getZMatrixDepth(2000, 0) == -7);
    assert(getZMatrixDepth(9999, 1500) == -27);
    assert(getZMatrixDepth(9999, 9999) == -37);

    assert(adjustCompensationMatrix(-20));
    assert(g_offsetZCompensationSteps == -20 && g_ZCompensationMax == -56);
    assert(getZMatrixDepth(1500, 1500) == -25 && !g_ZMatrixChangedInRam);
    // A representable measured contact is insufficient: every shifted
    // cell must fit, including the reserved positive endpoint.
    short beforeShift[COMPENSATION_MATRIX_MAX_X][COMPENSATION_MATRIX_MAX_Y];
    std::memcpy(beforeShift, g_ZCompensationMatrix, sizeof(beforeShift));
    for (long rejected : {-32769L, -32768L, 32767L, 32768L, 2147483647L, -2147483647L-1}) {
        assert(!adjustCompensationMatrix(rejected));
        assert(!std::memcmp(beforeShift, g_ZCompensationMatrix, sizeof(beforeShift)));
        assert(g_offsetZCompensationSteps == -20 && g_ZCompensationMax == -56);
    }
    assert(adjustCompensationMatrix(-32732));
    assert(g_offsetZCompensationSteps == -32732 && g_ZCompensationMax == INT16_MIN);
    // A delta > INT16_MAX can legitimately move all cells without
    // overflowing an individual depth; retain full-width subtraction.
    assert(adjustCompensationMatrix(32766));
    assert(g_offsetZCompensationSteps == 32766 && g_ZCompensationMax == 32730);
    assert(adjustCompensationMatrix(-20));
    assert(!std::memcmp(beforeShift, g_ZCompensationMatrix, sizeof(beforeShift)));
    // A representable local target can overflow a higher neighboring cell.
    g_ZCompensationMatrix[1][1] = -56;
    g_ZCompensationMatrix[2][1] = -20;
    determineCompensationOffsetZ();
    std::memcpy(beforeShift, g_ZCompensationMatrix, sizeof(beforeShift));
    assert(!adjustCompensationMatrix(32766));
    assert(!std::memcmp(beforeShift, g_ZCompensationMatrix, sizeof(beforeShift)));
    assert(g_offsetZCompensationSteps == -20 && g_ZCompensationMax == -56);
    setMatrixNull();
    assert(g_ZMatrixChangedInRam && g_offsetZCompensationSteps == 0 && g_ZCompensationMax == 0);
    g_ZCompensationMatrix[3][2] = -250;
    g_ZMatrixChangedInRam = false;
    fixKeramikLochInMatrix();
    assert(g_ZCompensationMatrix[3][2] == 0 && g_ZMatrixChangedInRam);
    assert(g_offsetZCompensationSteps == 0 && g_ZCompensationMax == 0);
    assert(g_ZCompensationMatrix[1][0] == 10 && g_ZCompensationMatrix[0][1] == 10);
    g_ZMatrixChangedInRam = false;
    fixKeramikLochInMatrix();
    assert(!g_ZMatrixChangedInRam);
    g_ZCompensationMatrix[1][1] = -250;
    fixKeramikLochInMatrix();
    assert(g_ZCompensationMatrix[1][1] == -250 && !g_ZMatrixChangedInRam);

    setMatrixNull();
    g_ZMatrixChangedInRam = false;
    g_ZCompensationMatrix[2][2] = INT16_MIN;
    g_ZCompensationMatrix[1][2] = -9;
    fixKeramikLochInMatrix();
    assert(g_ZCompensationMatrix[2][2] == -1 && g_ZMatrixChangedInRam);

    storeMatrix(COMPENSATION_MATRIX_MAX_X, 2);
    assert(loadCompensationMatrix(sector) != 0 && payloadReads == 0 && !g_ZCompensationMatrix[0][0]);
    storeMatrix(2, COMPENSATION_MATRIX_MAX_Y);
    assert(loadCompensationMatrix(sector) != 0 && payloadReads == 0 && !g_ZCompensationMatrix[0][0]);
    storeMatrix(2, 1);
    assert(loadCompensationMatrix(sector) != 0 && payloadReads == 0);
    storeMatrix(2, 2, 0);
    assert(loadCompensationMatrix(sector) != 0 && payloadReads == 0);
    storeMatrix(2, 2, 3);
    assert(loadCompensationMatrix(sector) != 0 && payloadReads == 0);
    storeMatrix(2, 2, 16);
    assert(loadCompensationMatrix(sector) == 0 && g_ZCompensationMatrix[2][2] == -22);
    storeWord(payload + 2 * (1 * 3 + 1), 0x7fff);
    assert(loadCompensationMatrix(sector) != 0 && !g_ZCompensationMatrix[0][0]);
    storeMatrix(2, 2);
    assert(loadCompensationMatrix(sector) == 0);
    readFailure = payload + 7;
    assert(loadCompensationMatrix(sector) != 0 && !g_ZCompensationMatrix[0][0]);
    readFailure = -1;
    assert(loadCompensationMatrix(sector) == 0);
    storeWord(payload, EEPROM_FORMAT - 1);
    assert(loadCompensationMatrix(sector) != 0 && !g_ZCompensationMatrix[0][0]);

    storeMatrix(COMPENSATION_MATRIX_MAX_X - 1, COMPENSATION_MATRIX_MAX_Y - 1);
    assert(loadCompensationMatrix(sector) == 0);
    Printer::setAxisLengthMm(X_AXIS, 51);
    g_ZCompensationMatrix[0][0] = BedMatrix::scanGridMarker;
    assert(prepareCompensationMatrix() != 0 && g_ZCompensationMatrix[1][0] == 10);
    Printer::setAxisLengthMm(X_AXIS, 50);
    Printer::setAxisLengthMm(Y_AXIS, 41);
    assert(prepareCompensationMatrix() != 0 && g_ZCompensationMatrix[0][1] == 10);

    storeMatrix(COMPENSATION_MATRIX_MAX_X - 2, COMPENSATION_MATRIX_MAX_Y - 2);
    assert(loadCompensationMatrix(sector) == 0);
    g_ZCompensationMatrix[0][0] = BedMatrix::scanGridMarker;
    assert(prepareCompensationMatrix() == 0);
    assert(g_ZCompensationMatrix[0][0] == EEPROM_FORMAT);
    assert(g_uZMatrixMax[X_AXIS] == COMPENSATION_MATRIX_MAX_X - 1);
    assert(g_uZMatrixMax[Y_AXIS] == COMPENSATION_MATRIX_MAX_Y - 1);
    assert(g_ZCompensationMatrix[1][0] == 0 && g_ZCompensationMatrix[0][1] == 0);
    assert(g_ZCompensationMatrix[5][0] == 50 && g_ZCompensationMatrix[0][4] == 41);
    assert(g_ZCompensationMatrix[5][4] == g_ZCompensationMatrix[4][3]);

    g_ZMatrixChangedInRam = true;
    writeProtected = true;
    assert(!saveCompensationMatrix(sector));
    assert(g_ZMatrixChangedInRam && ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector) == EEPROM_FORMAT);
    writeProtected = false;
    writeFailure = payload + 7;
    assert(!saveCompensationMatrix(sector));
    assert(g_ZMatrixChangedInRam && ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector) == 0);
    writeFailure = -1;
    assert(saveCompensationMatrix(sector * 2) && g_ZMatrixChangedInRam);
    assert(saveActiveBedMatrix() && !g_ZMatrixChangedInRam);
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector) == EEPROM_FORMAT);
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector + EEPROM_OFFSET_DIMENSION_X) == g_uZMatrixMax[X_AXIS]);
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector + EEPROM_OFFSET_DIMENSION_Y) == g_uZMatrixMax[Y_AXIS]);
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector + EEPROM_OFFSET_MICRO_STEPS) == 32);
    unsigned offset = payload;
    for (unsigned x = 0; x <= g_uZMatrixMax[X_AXIS]; ++x)
        for (unsigned y = 0; y <= g_uZMatrixMax[Y_AXIS]; ++y) {
            const uint16_t word = static_cast<uint16_t>(g_ZCompensationMatrix[x][y]);
            assert(eeprom[offset++] == (word >> 8));
            assert(eeprom[offset++] == (word & 0xff));
        }
    assert(loadCompensationMatrix(sector) == 0 && g_ZCompensationMatrix[0][4] == 41);

    const unsigned writesBefore = writes;
    scanning = true;
    assert(!saveCompensationMatrix(sector) && writes == writesBefore);
    scanning = false;
    initCompensationMatrix();
    assert(!saveCompensationMatrix(sector) && writes == writesBefore);
    assert(loadCompensationMatrix(sector) == 0);
    assert(clearCompensationMatrix(sector) && loadCompensationMatrix(sector) != 0);

    storeWord(EEPROM_OFFSET_ACTIVE_HEAT_BED_Z_MATRIX, 1);
    writeProtected = true;
    assert(!saveActiveHeatBedToExtEEPROM(2));
    assert(loadActiveHeatBedFromExtEEPROM() && g_nActiveHeatBed == 1);
    writeProtected = false;
    assert(saveActiveHeatBedToExtEEPROM(2) && loadActiveHeatBedFromExtEEPROM() && g_nActiveHeatBed == 2);

    // Every eligible old sector must be invalidated before settings
    // acknowledgement, including inactive slots. Preserve unrelated words.
    for(unsigned slot=1;slot<=EEPROM_MAX_HEAT_BED_SECTORS;++slot) {
        storeWord(slot*EEPROM_SECTOR_SIZE,EEPROM_FORMAT);
        storeWord(slot*EEPROM_SECTOR_SIZE+2,0x1234);
    }
    writeProtected=true;
    assert(!invalidateStoredMatrixMarkers(nullptr));
    writeProtected=false;
    writeFailure=3*EEPROM_SECTOR_SIZE+1;
    assert(!invalidateStoredMatrixMarkers(nullptr));
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,EEPROM_SECTOR_SIZE)==0);
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,4*EEPROM_SECTOR_SIZE)==EEPROM_FORMAT);
    writeFailure=-1;
    readFailure=5*EEPROM_SECTOR_SIZE;
    assert(!invalidateStoredMatrixMarkers(nullptr));
    readFailure=-1;
    assert(invalidateStoredMatrixMarkers(nullptr));
    const auto cleanWrites=writes;
    assert(invalidateStoredMatrixMarkers(nullptr) && writes==cleanWrites);
    for(unsigned slot=1;slot<=EEPROM_MAX_HEAT_BED_SECTORS;++slot) {
        assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,slot*EEPROM_SECTOR_SIZE)==0);
        assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,slot*EEPROM_SECTOR_SIZE+2)==0x1234);
    }
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,EEPROM_OFFSET_ACTIVE_HEAT_BED_Z_MATRIX)==2);
}
