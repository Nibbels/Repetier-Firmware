#!/usr/bin/env python3
"""Compose the exact qualified #328 trees, retaining the P0 slot/IRQ contract.

All inputs are immutable worktrees of verified trees; only deltas from #279
are merged. No production writes, retired selectors, or wholesale older
fixture replacement. Fail on any unreviewed hunk.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import importlib.util
spec=importlib.util.spec_from_file_location("p0_reconcile",Path(__file__).with_name("current-p0-reconcile.py"))
reconcile=importlib.util.module_from_spec(spec)
spec.loader.exec_module(reconcile)
git,merge,digest=reconcile.git,reconcile.merge,reconcile.digest


def resolve(name, data):
    text=data.decode()
    pattern=re.compile(r'^<<<<<<<[^\n]*\n(.*?)^=======\n(.*?)^>>>>>>>[^\n]*\n', re.M|re.S)
    matches=list(pattern.finditer(text))
    assert len(matches)==1,(name,text)
    if name=="tests/task0034-guarded-drive.cpp":
        m=matches[0]
        p0,period=m.groups()
        assert p0.strip()=="if(guarded)assert(StepExecutor::stepsPerInterrupt() == 1);"
        assert period.strip()=="""if (PrintLine::directMoveActive()) assert(StepExecutor::stepsPerInterrupt() == 1);
        assert(StepExecutor::stepsPerTimerCall==4);
        assert(StepExecutor::stepIntervalTicks==10000);"""
        # P0 checks guarded retirement as well, and the added owner
        # assertions cover the suspended queue for normal and guarded.
        resolved=period.replace("if (PrintLine::directMoveActive())","if (guarded || PrintLine::directMoveActive())")
        return (text[:m.start()]+resolved+text[m.end():]).encode()
    assert name=="Repetier/StepExecutor.cpp",name
    m=matches[0]
    p0,period=m.groups()
    assert p0.count("HAL::allowInterrupts();")==1
    assert p0.count("HAL::forbidInterrupts();")==1
    assert 'asm volatile("" : : "g"(interval) : "memory");' in p0
    assert "const uint32_t interval = HAL::CPUDivU2(start);" in p0
    assert "stepIntervalTicks = interval < minimumStepIntervalTicks ? minimumStepIntervalTicks : interval;" in p0
    assert period.strip()=="""const uint32_t period = HAL::CPUDivU2(start);
            guardedIntervalTicks = period < minimumStepIntervalTicks
                ? minimumStepIntervalTicks : period;"""
    # Lookup stays open to non-Timer1 IRQs as established by P0.
    # Only the Timer1-owned destination changes.
    resolved=p0.replace("stepIntervalTicks = interval","guardedIntervalTicks = interval")
    return (text[:m.start()]+resolved+text[m.end():]).encode()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("source","base","period","cmp","out"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    roots={k:getattr(a,k).resolve() for k in ("source","base","period","cmp")}
    expected={"source":"694a43968f6b58d737bd3545a61b2ef78dd9adf5",
              "base":"7a479e80d69dcdbb7bd979d6c8c9d8143d30a899",
              "period":"35641566eb9d7806eebe69cbd3716208d1f48eb2",
              "cmp":"08289f86b117dc0d0051475f0b46a0bd7636cdda"}
    for k,root in roots.items():
        assert git(root,"rev-parse","HEAD^{tree}")==expected[k]
        assert not git(root,"status","--porcelain")
        assert subprocess.run(["git","-C",str(root),"symbolic-ref","-q","HEAD"],capture_output=True).returncode==1
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    source=roots["source"]
    base=roots["base"]
    result={"trees":expected,"stages":[]}
    def record():
        (out/"composition.json").write_text(json.dumps(result,indent=2)+"\n")
    for kind in ("period","cmp"):
        other=roots[kind]
        paths=git(other,"diff","--name-only","--no-renames",git(base,"rev-parse","HEAD"),"HEAD").splitlines()
        assert all(n.startswith(("Repetier/","tests/")) for n in paths)
        stage={"kind":kind,"files":[],"conflicts":[]};result["stages"].append(stage)
        pending={}
        for name in paths:
            b=base/name; o=other/name; s=source/name
            assert o.is_file(),name
            if not b.exists():
                assert not s.exists(),name
                data=o.read_bytes();rc=0
            else:
                assert s.is_file(),name
                rc,data=merge(s.read_bytes(),b.read_bytes(),o.read_bytes())
            resolved=False
            if rc:
                conflict=out/"conflicts"/kind/name;conflict.parent.mkdir(parents=True,exist_ok=True);conflict.write_bytes(data)
                if kind=="period" and name in {"Repetier/StepExecutor.cpp","tests/task0034-guarded-drive.cpp"}:
                    data=resolve(name,data);resolved=True
                else:
                    stage["conflicts"].append(name);continue
            pending[name]=data
            stage["files"].append({"name":name,"sha256":digest(data),"explicit_resolution":resolved})
        record()
        assert not stage["conflicts"],stage["conflicts"]
        for name,data in pending.items():
            (source/name).write_bytes(data)
        subprocess.run(["git","-C",str(source),"add","--",*pending],check=True)
        subprocess.run(["git","-C",str(source),"diff","--cached","--check"],check=True)
        subprocess.run(["git","-C",str(source),"-c","user.name=Task0032","-c","user.email=task0032@localhost",
                        "commit","-m","Compose qualified "+kind+" delta without restoring historical P0"],check=True)
        stage["tree"]=git(source,"rev-parse","HEAD^{tree}")
        stage["commit"]=git(source,"rev-parse","HEAD")
        record()
    print("Combined exact #328 deltas:",result["stages"][-1]["tree"],flush=True)


if __name__=="__main__":main()
