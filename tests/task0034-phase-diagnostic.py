#!/usr/bin/env python3
"""Exercise directional hypotheses without claiming a firmware proof."""
import importlib.util
from pathlib import Path
import sys
sys.dont_write_bytecode=True
path=Path(__file__).resolve().parents[1]/"tools/task0034/contextual-stack-diagnostic.py"
sys.path.insert(0,str(path.parent))
spec=importlib.util.spec_from_file_location("diagnostic",path)
d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
assert len(d.GUARDS+d.PHASE_GUARDS)==7
blocked={(1,3),(1,4),(1,5),(1,6),(3,1),(4,1),(5,1),(6,1),(6,3),(6,4),(6,5)}
for entering in range(7):
    for mask in range(1<<7):
        expected=not any((entering,i) in blocked and mask&(1<<i) for i in range(7))
        assert d.phase_compatible(mask,entering)==expected
assert not d.phase_compatible(1<<6,1) # autotune owns panel, no scan at admission
# Distinguish the frame that owns the stack bytes from the actual
# instruction owner after a tail transfer. Never grant a new guard
# by accepting the frame name or skipping an unmodeled tail entry.
from copy import deepcopy
cases=[
    ("UIDisplay::executeAction(int)", "UIDisplay::slowAction()"),
    ("dispatchScanWork(bool)", "handleScanWorkTasks(bool)"),
    ("servicePrintFeatures()", "loopFeatures()"),
    ("PrintPause::dispatchPendingMotion()", "PrintPause::serviceMotion()"),
    ("GCodeInput::runOutputProgram()", "GCodeInput::executeOutputProgram()"),
]
frame={"main":"main", "frames":[{"address":"main","name":"main","localPeakBytes":8}],
       "calls":[], "tailTransfers":[]}
for index,(callee,caller) in enumerate(cases):
    address=str(index)
    frame["frames"].append({"address":address,"name":callee,"localPeakBytes":5})
    frame["calls"].append({"caller":"main","callee":address,
                           "sites":[{"pc":address,"callerBytes":8,"physicalCaller":caller}]})
assert d.diagnostic(frame)["diagnosticBytes"]==13
def reject(candidate,reason):
    try:
        d.diagnostic(candidate)
    except AssertionError as exc:
        assert reason in str(exc), exc
    else:
        raise AssertionError("unreviewed path accepted")
bad=deepcopy(frame);bad["calls"][1]["sites"][0]["physicalCaller"]="unreviewed()"
reject(bad,"unreviewed guard caller")
bad=deepcopy(frame);bad["calls"][4]["sites"][0]["physicalCaller"]="unreviewed()"
reject(bad,"unreviewed guard caller")
for target,reason in [("dispatchScanWork(bool)","unreviewed tail guard entry"),
                      ("UIDisplay::parse(char*, bool, bool)","unreviewed tail LCD entry")]:
    bad=deepcopy(frame);bad["tailTransfers"].append({"physicalTarget":target})
    reject(bad,reason)
home=deepcopy(frame)
home["frames"].append({"address":"home","name":"Printer::homeAxis(bool, bool, bool)","localPeakBytes":30})
home["calls"].append({"caller":"main","callee":"home","sites":[{"pc":"home","callerBytes":8,"physicalCaller":"Commands::executeGCode(GCode*)"}]})
for address in ("0","1"):
    home["calls"].append({"caller":"home","callee":address,"sites":[{"pc":"nested"+address,"callerBytes":25,"physicalCaller":cases[int(address)][1]}]})
r=d.diagnostic(home)
assert r["diagnosticBytes"]==38
assert r["prunedContextEdges"]["UIDisplay::executeAction("]==1
assert r["prunedContextEdges"]["homing excludes scan dispatch"]==1
bad=deepcopy(home);bad["calls"][-3]["sites"][0]["physicalCaller"]="unreviewed()"
reject(bad,"unreviewed homing caller")
bad=deepcopy(home);bad["tailTransfers"].append({"physicalTarget":"Printer::homeAxis(bool, bool, bool)"})
reject(bad,"unreviewed tail homing entry")
operator=deepcopy(home)
wrapper="Printer::homeAxesAndEnableCompensation(bool, bool, bool)"
operator["frames"].append({"address":"action","name":wrapper,"localPeakBytes":8})
operator["calls"][-3]={"caller":"action","callee":"home",
    "sites":[{"pc":"home","callerBytes":8,"physicalCaller":wrapper}]}
operator["calls"].append({"caller":"main","callee":"action",
    "sites":[{"pc":"action","callerBytes":8,"physicalCaller":"UIDisplay::executeCommandAction(int)"}]})
assert d.diagnostic(operator,split_homing=True)["diagnosticBytes"]==46
bad=deepcopy(operator);bad["calls"][-1]["sites"][0]["physicalCaller"]="dispatchScanWork(bool)"
try:
    d.diagnostic(bad,split_homing=True)
except AssertionError as exc:
    assert "unreviewed home action caller" in str(exc), exc
else:
    raise AssertionError("scan caller accepted by operator homing action")
bad=deepcopy(frame);bad["calls"][0]["sites"][0]["physicalCaller"]=d.HOST_MACHINE+"GCode*)"
reject(bad,"unreviewed host dispatch owner")
print("Task0034 phase diagnostic: 896 directional masks + 11 callsite/tail fixtures PASS")

# The completion replacement must NOT acquire a new stack-pruning privilege.
# Keep the historical script fixture above for exact historical archives.
completion=deepcopy(frame)
completion["frames"].pop()
completion["calls"].pop()
completion["frames"].append({"address":"completion","name":"PrintJob::presentObject(bool)","localPeakBytes":30})
completion["calls"].append({"caller":"main","callee":"completion",
    "sites":[{"pc":"completion","callerBytes":8,"physicalCaller":"PrintJob::runCompletion(bool)"}]})
result=d.diagnostic(completion,completion_owner=True)
assert result["diagnosticBytes"]==38 and result["completionOwnerWithoutExtraPruning"]
assert "internal program owner" not in result["guardCallers"]
recursive=deepcopy(completion)
recursive["calls"].append({"caller":"completion","callee":"completion",
    "sites":[{"pc":"recursive","callerBytes":10,"physicalCaller":"PrintJob::presentObject(bool)"}]})
for candidate,options,reason in (
    (recursive,{},"unresolved recursion"),
    (completion,{"phase":True},"completion owner not reviewed"),
    (completion,{"reviewed_owners":True},"completion owner not reviewed"),
):
    try:
        d.diagnostic(candidate,completion_owner=True,**options)
    except ValueError as exc:
        assert reason in str(exc), exc
    else:
        raise AssertionError("unreviewed completion pruning accepted")
print("Task0034 completion stack diagnostic: no new pruning, 3 negative controls PASS")

# The two reviewed lifetime rules require exact prepared-worker callers,
# even when the broad experimental phase model is disabled.
life=deepcopy(frame)
for i,(prefix,allowed) in enumerate(d.REVIEWED_ENTRY_CALLERS.items()):
    address="life"+str(i)
    life["frames"].append({"address":address,"name":prefix+")","localPeakBytes":6})
    caller=allowed[0]+")"
    life["calls"].append({"caller":"main","callee":address,
        "sites":[{"pc":address,"callerBytes":8,"physicalCaller":caller}]})
assert d.diagnostic(life,reviewed_owners=True)["diagnosticBytes"]==14
bad=deepcopy(life)
bad["calls"][-1]["sites"][0]["physicalCaller"]="unreviewed()"
try:
    d.diagnostic(bad,reviewed_owners=True)
except AssertionError as exc:
    assert "unreviewed lifetime caller" in str(exc)
else:
    raise AssertionError("unreviewed lifetime entry accepted")
bad=deepcopy(life)
bad["tailTransfers"].append({"physicalTarget":"StartLine::runPrepared(GCode&)"})
try:
    d.diagnostic(bad,reviewed_owners=True)
except AssertionError as exc:
    assert "unreviewed lifetime tail entry" in str(exc)
else:
    raise AssertionError("unreviewed lifetime tail accepted")
# Exercise the exact conditional linked table checker without AVR tools.
sg_spec=importlib.util.spec_from_file_location('switch_guards',path.with_name('switch-table-guards.py'))
sg=importlib.util.module_from_spec(sg_spec);sg_spec.loader.exec_module(sg)
sg.self_test()


# Exercise the homing source contract itself, so a harmless reviewed UI
# context marker cannot break linked diagnostics after all host builds pass.
# Other lifetime assumptions above and all admission/settlement guards stay.
class HomingSourceArchive:
    def __init__(self, sources):
        self.sources=sources
    def read(self, name):
        return self.sources[name].encode()
    def namelist(self):
        return list(self.sources)

firmware=path.parents[2]/"Repetier"
names=("Homing.cpp", "Ui.h", "PanelMotion.cpp", "UiActions.cpp",
       "HeatBedScan.cpp", "ZOffsetScan.cpp", "ScanProbe.cpp")
current={name:(firmware/name).read_text() for name in names}
motion=(firmware/"GCodeMotion.cpp").read_text()
guards=("if (!isHomingAllowed())",)*3

def homing_source_check(sources):
    return d.review_homing_source(HomingSourceArchive(sources), "", motion,
                                  "source-contract", guards)

assert homing_source_check(current)
# Preserve the marker-free admission shape from before CU-069. The header
# projection models only the API queried by review_homing_source; the full
# historical/current ownership anchors remain checked by inventory().
legacy=dict(current)
legacy["Homing.cpp"]=legacy["Homing.cpp"].replace("    panelExclusion.markHoming();\n", "")
legacy["Ui.h"]="\n".join(d.ANCHORS["Ui.h"])
assert homing_source_check(legacy)
# The diagnostic also supports original lowercase evidence filenames.
lowercase=dict(legacy);lowercase["ui.h"]=lowercase.pop("Ui.h")
assert homing_source_check(lowercase)

scope="UIDisplay::ScopedActionExclusion panelExclusion(uid);"
marker="panelExclusion.markHoming();"
mutations=(
    (scope, "", "missing exclusion scope"),
    (marker, "", "missing menu marker"),
    (scope+"\n    "+marker, scope+"\n    unreviewed();\n    "+marker, "work before marker"),
    ("uid.leaveMaintenanceForHost();", "unreviewed();\n    uid.leaveMaintenanceForHost();", "work before jog handoff"),
    ("Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Cancel);", "true;", "missing output drain"),
    ("Commands::PauseWait::Cancel", "Commands::PauseWait::Wait", "changed pause cancellation"),
    ("servicePanelJog();", "", "missing jog settlement"),
    ("if (isAnyScanRunning() && !Calibration::scanSession.dispatching())", "if (false)", "missing scan denial"),
)
for old,new,label in mutations:
    bad=dict(current)
    assert old in bad["Homing.cpp"],label
    bad["Homing.cpp"]=bad["Homing.cpp"].replace(old,new,1)
    try:
        homing_source_check(bad)
    except AssertionError:
        pass
    else:
        raise AssertionError("unreviewed homing source accepted: "+label)
bad=dict(current);bad["Ui.h"]=legacy["Ui.h"]
try:
    homing_source_check(bad)
except AssertionError:
    pass
else:
    raise AssertionError("menu marker accepted without matching scope API")
print("Task0034 homing source contract: current + historical/lowercase forms, 9 negative controls PASS")
