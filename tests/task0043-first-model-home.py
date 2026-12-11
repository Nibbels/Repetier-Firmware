"""Private first-model permission across the existing six actual home owners.

Model slots seed the shared policy; nominal publication/execution is proved by
the separate first-model runner. Preserve all prior homing assertions and output.
Physical homing opportunities, queue progress and E balance remain supplied.
"""
import os
from pathlib import Path
import runpy
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True


MODEL = r'''
constexpr uint8_t FLAG_JOIN_FIRST_LAYER=32;
constexpr int32_t oneMM=1280;
#include "task0043-first-model-policy.inc"
#include "task0043-observation-fence.inc"
static FirstModelLayer homeModel;
static Fence homeModelFence;
static PrintLine homeOldModel;
static bool homeModelActive=false,homeWantUnused=true;
static unsigned homeModelReferences=0,homeModelCallbacks=0,homeModelCases=0;
static void checkHomeModelPermission(){
    if(homeModelActive)
        assert(homeModel.unusedOpening()==homeWantUnused&&"homing changed first-model opening permission");
}
static PrintLine modelSeed(){
    PrintLine move;
    move.dir=153;move.joinFlags=FLAG_JOIN_EXTRUDING;move.primaryAxis=X_AXIS;
    move.delta[X_AXIS]=20;move.delta[E_AXIS]=3;move.stepsRemaining=19;
    return move;
}
static void seedHomeModel(){
    homeModel=FirstModelLayer{};homeModelReferences=0;homeModelActive=true;
    homeOldModel=modelSeed();
    InterruptProtectedBlock lock;
    if(!homeWantUnused){
        assert(homeModel.publish(homeOldModel,256,true,false,true));
        assert(homeModel.minimumHeight()==0);
        assert(homeModel.activate(homeOldModel,256)==FirstModelLayer::Change::First);
        auto later=modelSeed();assert(homeModel.publish(later,512,true,false,true));
        assert(homeModel.minimumHeight()==256);
        assert(homeModel.eligible(&homeOldModel,256,true,true));
    }
    checkHomeModelPermission();
    homeModelFence.discardLocked();
    assert(homeModelFence.beginLocked()&&homeModelFence.prepareLocked());
}
static void retireHomeModel(){
    if(!homeModelActive)return;
    InterruptProtectedBlock lock;
    homeModel.loseReference();
    homeModelFence.revokeLocked();++homeModelReferences;
    checkHomeModelPermission();
}
static void observeHomeModelPressure(){
    assert(homeModelActive&&homeModelReferences&&"reference retirement must precede the CMP callback");
    checkHomeModelPermission();++homeModelCallbacks;
    InterruptProtectedBlock lock;
    assert(!homeModel.eligible(&homeOldModel,256,true,true));
    // A prepared observation cannot be revived or replaced during this wait.
    assert(!homeModelFence.beginLocked()&&!homeModelFence.prepareLocked());
}
'''


def inputs(tests):
    common = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    replace, section = common["replace"], common["section"]
    builder = runpy.run_path(str(tests / "task0043-cmp-homeaxis.py"))
    fw, fixture, pieces, _ = builder["homeaxis_inputs"](tests)
    source = (tests / "task0043-cmp-homeaxis.inc").read_text()
    motion = (fw / "Motion.h").read_text()
    flags = section(motion, "constexpr int FLAG_WARMUP", "enum DirectMovePhase")
    queue_flag = next(row for row in flags.splitlines() if row.startswith("constexpr int FLAG_QUEUE_TASK"))
    flags = replace(flags, queue_flag + "\n", "")  # Already emitted by homeaxis_inputs.
    source = replace(source, "struct PrintLine {\n", flags + "struct PrintLine {\n")
    source = replace(source, "    uint8_t flags=0;\n", """    uint8_t flags=0,joinFlags=0,dir=0,primaryAxis=X_AXIS;
    int32_t delta[4]{},stepsRemaining=0;
""" + section(motion, "    inline bool isXPositiveMove()", "    static const MoveQueue& queuedMoves()")
        + section(motion, "    inline bool isWarmUp() const", "    inline void setWaitForXLinesFilled(")
        + next(row + "\n" for row in motion.splitlines() if row.startswith("    QueueTask queueTaskId()")))
    source = replace(source, "enum FirmwareState {Processing,Paused};", MODEL + "\nenum FirmwareState {Processing,Paused};")
    pieces["disable.inc"] = replace(pieces["disable.inc"], "void Printer::disableCMPnow() {",
                                     "void Printer::disableCMPnow() {\n    retireHomeModel();")
    source = replace(source, "static void checkSelection(){", "static void checkSelection(){\n    checkHomeModelPermission();")
    source = replace(source, "void serviceStrainGauge(){", "void serviceStrainGauge(){\n    observeHomeModelPressure();")
    source = replace(source, "    resetHome(value);", "    homeModelActive=false;resetHome(value);seedHomeModel();")
    source = replace(source, '    std::printf("Task0043 homeAxis %s:', '''    checkHomeModelPermission();
    // The actual outer owner disables CMP even after a paused tail refusal.
    assert(homeModelReferences);
    {
        InterruptProtectedBlock lock;
        assert(homeModelFence.takeLocked()==!homeModelReferences&&"homing revived a prepared old observation");
    }
    {
        InterruptProtectedBlock lock;
        if(homeModelReferences)assert(!homeModel.eligible(&homeOldModel,256,true,true));
        if(areAxisHomed()&&zMotion.compensationEnabled()){
            auto next=modelSeed();
            assert(homeModel.publish(next,256,true,false,true)==homeWantUnused);
            assert(homeModel.activate(next,256)==(homeWantUnused?FirstModelLayer::Change::First:FirstModelLayer::Change::None));
        }
    }
    ++homeModelCases;homeModelActive=false;
    std::printf("Task0043 homeAxis %s:''')
    source = replace(source, "int main(){", "static void homeCases(){")
    source += '''
#if !defined(TASK0043_HOMEAXIS_SUPPORT) && !defined(TASK0043_HOMEAXIS_PRINTER)
int main(){
    homeWantUnused=true;homeCases();
    homeWantUnused=false;homeCases();
    assert(homeModelCases==(NUM_EXTRUDER==1?10:2)&&homeModelCallbacks);
}
#endif
'''
    pieces["task0043-cmp-homeaxis.inc"] = source
    pieces["task0043-first-model-policy.inc"] = (tests / "task0043-first-model-policy.inc").read_text()
    return fw, fixture, pieces, replace


def main():
    tests = Path(__file__).resolve().parent
    fw, fixture, pieces, replace = inputs(tests)
    with TemporaryDirectory(prefix="rfx-task0043-first-model-home-") as temp:
        build = Path(temp)
        (build / "first-model-home.cpp").write_text(fixture)
        for name, value in pieces.items():
            (build / name).write_text(value)
        policy = pieces["task0043-first-model-policy.inc"]
        for name, count, mutated in (("single", 1, False), ("dual", 2, False), ("home-rearms", 1, True)):
            candidate = replace(policy, "void loseReference(){minimum_=INT32_MIN;}",
                                "void loseReference(){minimum_=INT32_MIN;unused_=true;}") if mutated else policy
            (build / "task0043-first-model-policy.inc").write_text(candidate)
            exe = build / name
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all", "-DNUM_EXTRUDER=" + str(count),
                            "-I", str(build), "-I", str(tests), "-I", str(fw),
                            str(build / "first-model-home.cpp"), "-o", str(exe)], check=True, cwd=build)
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30, cwd=build)
            if mutated:
                assert result.returncode == -signal.SIGABRT, (name, result.returncode, result.stderr)
                assert "homing changed first-model opening permission" in result.stderr, result.stderr
            else:
                assert result.returncode == 0, (name, result.returncode, result.stderr)
                rows = result.stdout.splitlines(keepends=True)
                assert len(rows) == (12 if count == 1 else 4), rows
                midpoint = len(rows) // 2
                assert rows[:midpoint] == rows[midpoint:], "first-model policy changed the original homing results"
                print("".join(rows[:midpoint]), end="")
        print("Task0043 first-model home: 12 actual full/partial/failed/paused/tool cases; unused/consumed permission and sticky CMP fence preserved; compiled G28-rearm mutation rejected PASS")


if __name__ == "__main__":
    main()
