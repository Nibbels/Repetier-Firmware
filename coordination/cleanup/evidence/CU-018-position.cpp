#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <limits>
constexpr int X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;
constexpr int Z_VALUE_MODE_Z_MIN = 1;
constexpr int Z_VALUE_MODE_LAYER = 3;
struct FakeZMotion {
    int32_t motor=0, nominal=0;
    int32_t motorSteps() const { return motor; }
    int32_t nominalSteps() const { return nominal; }
    int32_t motorOffsetSteps() const { return motor-nominal; }
};
struct FakeXYMotion { struct Snapshot { int32_t x,y; }; Snapshot nominalSnapshot() { return {80,160}; } };
struct FakeTarget { float work=0; float workOffsetMM(int axis) const { return axis==Z_AXIS ? work : 0; } float machineMM(int) { return 7; } };
struct Printer {
    static char ZMode;
    static FakeZMotion zMotion;
    static FakeXYMotion xyMotion;
    static FakeTarget moveTarget;
    static float mmPerStep(int axis) {return axis==Z_AXIS?1.0f/1280:1.0f/80;}
    static char zDisplayMode() { return ZMode; }
    static void restoreZDisplayMode(char mode) { ZMode = mode; }
    static void toggleZDisplayMode() { ZMode = ZMode == 1 ? 2 : 1; }
    static inline float currentZPositionMM() {
        if (Printer::ZMode == Z_VALUE_MODE_Z_MIN) {
            // show the Enstop distance
            return zMotion.motorSteps() * Printer::mmPerStep(Z_AXIS);
        }

        // Z_VALUE_MODE_LAYER:
        // show the G-Code Commanded Z
        return zMotion.nominalSteps() * Printer::mmPerStep(Z_AXIS);
    } // currentZPositionMM
};
char Printer::ZMode=Z_VALUE_MODE_LAYER;
FakeZMotion Printer::zMotion;
FakeXYMotion Printer::xyMotion;
FakeTarget Printer::moveTarget;
struct Com {
    enum Field {tXColon,tSpaceYColon,tSpaceZColon,tSpaceEColon};
    static float values[4];
    static void printF(Field f, float value, int digits){assert(digits==2);values[f]=value;}
    static void printFLN(Field f, float value, int digits){printF(f,value,digits);}
};
float Com::values[4];
namespace Commands { void printCurrentPosition(); }
void Commands::printCurrentPosition() {
    // Wir zeigen dem Repetier-Host wo wir gerade stehen.
    // Hier ist die reine GCode-Position interessant, sonst würde das Einrechnen des GCode-Origin auch keinen Sinn machen.
    const auto xy = Printer::xyMotion.nominalSnapshot();
    float x = xy.x * Printer::mmPerStep(X_AXIS);
    float y = xy.y * Printer::mmPerStep(Y_AXIS);
    // Z bleibt ein Sonderfall. Normalerweise auch hier GCode-Position
    float z = Printer::currentZPositionMM();

    x += Printer::moveTarget.workOffsetMM(X_AXIS);
    y += Printer::moveTarget.workOffsetMM(Y_AXIS);
    z += Printer::moveTarget.workOffsetMM(Z_AXIS);

    Com::printF(Com::tXColon, x, 2);
    Com::printF(Com::tSpaceYColon, y, 2);
    Com::printF(Com::tSpaceZColon, z, 2);
    Com::printFLN(Com::tSpaceEColon, Printer::moveTarget.machineMM(E_AXIS), 2);
} // printCurrentPosition
int main(){
    unsigned cases=0;
    for (int32_t n : {int32_t(-2560),int32_t(0),int32_t(12800)}) {
        for (int32_t diff : {int32_t(-640),int32_t(0),int32_t(320)}) {
            for (float work : {-2.0f,0.0f,3.0f}) {
                Printer::zMotion.motor=n+diff; Printer::zMotion.nominal=n; Printer::moveTarget.work=work;
                for(char mode=1;mode<=3;++mode){
                    Printer::restoreZDisplayMode(mode);
                    Commands::printCurrentPosition();
                    float expected=float(mode==1?n+diff:n)/1280.f+work;
                    assert(std::fabs(Com::values[Com::tSpaceZColon]-expected)<1e-5f);
                    assert(Com::values[Com::tXColon]==1 && Com::values[Com::tSpaceYColon]==2 && Com::values[Com::tSpaceEColon]==7);
                    float proposed=float(n)/1280.f+work;
                    assert(std::fabs((Com::values[Com::tSpaceZColon]-proposed) - (mode==1?float(diff)/1280.f:0))<1e-5f);
                    Printer::toggleZDisplayMode(); assert(Printer::zDisplayMode()==(mode==1?2:1));
                    Printer::toggleZDisplayMode(); assert(Printer::zDisplayMode()==(mode==1?1:2));
                    assert(Printer::zMotion.motor==n+diff && Printer::zMotion.nominal==n);
                    ++cases;
                }
            }
        }
    }
    Printer::zMotion.motor=13120; Printer::zMotion.nominal=12800; Printer::moveTarget.work=2;
    for(char mode=1;mode<=3;++mode){Printer::restoreZDisplayMode(mode);Commands::printCurrentPosition();std::printf("mode=%d LCD %.2f HostZ %.2f motor delta %.2f\n",int(mode),Printer::currentZPositionMM(),Com::values[Com::tSpaceZColon],float(Printer::zMotion.motorOffsetSteps())/1280.f);}
    std::printf("PASS: %u old-mode/nominal-host comparison cases (host model, actual method bodies)\n",cases);
}
