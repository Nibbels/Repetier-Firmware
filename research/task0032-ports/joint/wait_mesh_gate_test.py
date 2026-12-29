"""Finite gate, rounding and exclusion controls. Optional direct C++11 header replay."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_mesh_gate as gate, wait_mesh as mesh, zqueue_sense as sense


def follow(events,state=gate.INITIAL):
    for event in events:
        state = gate.advance(state,event)
    return state


class Gate(unittest.TestCase):
    def test_graph(self):
        paths = gate.closure()
        self.assertEqual(len(paths),10)
        for state,path in paths.items():
            self.assertEqual(follow(path),state)
            for event in gate.EVENTS:
                self.assertIn(gate.advance(state,event),paths)
            if state[0]=='Open':
                self.assertEqual(state,('Open',True,True))
                self.assertEqual(gate.advance(state,'increase'),gate.INITIAL)
            else:
                self.assertEqual(gate.advance(state,'increase'),state)
        self.assertRaises(ValueError,gate.advance,gate.INITIAL,'clear')

    def test_republish(self):
        open_gate = ('Open',True,True)
        self.assertEqual(follow(['settle','publish','convert'])[0],'Apply')
        self.assertEqual(follow(['publish','settle','revoke','convert'])[0],'Apply')
        self.assertEqual(follow(['publish','settle','publish','convert','revoke']),open_gate)
        self.assertEqual(follow(['increase','convert','increase'],open_gate),gate.INITIAL)
        self.assertEqual(follow(['require','settle','convert'],open_gate)[0],'Publish')
        self.assertEqual(follow(['suspend','require','publish','settle','convert'],open_gate)[0],'Editing')
        # A hypothetical stale publication after a matching one defeats
        # settlement. Such a writer must be excluded, even when enabled.
        bad = follow(['settle','convert'],('Apply',False,False))
        self.assertEqual(bad,('Open',False,False))
        self.assertNotIn(bad,gate.closure())

    def test_each_jump(self):
        self.assertEqual(gate.jumps(),(25,32,33))
        for ref,manual,maximum in ((0,0,32),(-50,0,33),(-3250,0,33),(125,-40,33)):
            offsets = [mesh.offset(s,ref,manual) for s in range(301)]
            for s,old in enumerate(offsets):
                for new in offsets[s:s+26]:
                    self.assertTrue(0<=new-old<=maximum)
                    for clearance in (0,13):
                        relief = 320-clearance-maximum
                        self.assertFalse(sense.delays(new+clearance,old-relief,True,False))

    def test_exclusions(self):
        self.assertEqual(mesh.offset(25,-50)-mesh.offset(0,-50),33)
        self.assertTrue(sense.delays(32,-289,True,False))  # signed half tie, D = 288
        self.assertTrue(sense.delays(mesh.offset(50),-288,True,False))  # two unchecked increases
        self.assertTrue(sense.delays(-1,mesh.offset(300),True,False))  # clear to zero, local depth 1
        self.assertTrue(sense.delays(mesh.offset(300),0,True,False))  # inherited zero on re-enable
        self.assertEqual(sense.increment(300,249,1),300)
        self.assertEqual(sense.increment(299,25,300),300)


PROBE = r"""
#include <cassert>
#include <iostream>
#include <string>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
struct InterruptProtectedBlock { InterruptProtectedBlock() {} };
#include "SenseOffsetControl.h"
#include "ZOffset.h"
int main() {
    std::string events;
    int expected;
    while (std::cin >> events >> expected) {
        SenseOffsetControl c(300);
        int value = 32;
        c.expectOffsetLocked(value);
        for (char event : events) {
            switch(event) {
            case 'p': c.targetPublishedLocked(value); break;
            case 's': c.observeSettlementLocked(7,true); break;
            case 'c': c.admitConversionLocked(8); break;
            case 'v': c.revokeObservationLocked(); break;
            case 'r': c.requireOffsetPublicationLocked(); break;
            case 'd': c.suspendOffsetEditLocked(); break;
            case 'e': c.expectOffsetLocked(value); break;
            case 'i': if (c.offsetReadyLocked()) c.expectOffsetLocked(++value); break;
            default: assert(false);
            }
        }
        assert(c.offsetReadyLocked() == expected);
    }
    SenseOffsetControl c(300);
    c.expectOffsetLocked(32);
    c.targetPublishedLocked(31);
    c.observeSettlementLocked(7,true);
    assert(!c.admitConversionLocked(8));
    c.targetPublishedLocked(32);
    c.observeSettlementLocked(7,false);
    assert(!c.admitConversionLocked(8));
    c.observeSettlementLocked(7,true);
    assert(!c.admitConversionLocked(7) && c.admitConversionLocked(8));

    // A foreign stale update after acceptance would not reclose the gate.
    c.expectOffsetLocked(64);
    c.targetPublishedLocked(64);
    c.targetPublishedLocked(32);
    c.observeSettlementLocked(9,true);
    assert(c.admitConversionLocked(10));

    bool wrapped = false;
    for (int16_t cap=1; cap<=300; ++cap) for (int16_t old=0; old<=300; ++old) {
        SenseOffsetControl control(cap);
        SenseOffsetControl::Decision d{};
        for (int i=0; i<10; ++i) d=control.observe(1500,old,{500,cap});
        assert(d.completed && (old>=cap || d.increment<=25));
        if (d.increment>25) wrapped = true;
        for (int ref : {0,-50}) {
            ZOffset offset;
            assert(offset.setPersistentOffset({ref,0},old,1280));
            int before = offset.effectiveSteps();
            offset.applySenseIncrement(offset.prepareSenseIncrement(d.increment,cap,1280));
            int lift = offset.senseMicrometers()-old;
            int jump = offset.effectiveSteps()-before;
            assert(lift>=0 && lift<=(old>=cap ? 0 : 25));
            assert(jump>=0 && jump<=(ref==0 ? 32 : 33));
        }
    }
    assert(wrapped);
}
"""


def host(root):
    gate.check(root)
    codes = dict(publish='p',settle='s',convert='c',revoke='v',require='r',
                 suspend='d',expect='e',increase='i')
    rows = []
    for path in gate.closure().values():
        for event in gate.EVENTS:
            for n in range(4):
                events = path+(event,)+('publish','settle','convert')[3-n:]
                rows.append(''.join(codes[e] for e in events)+' '+str(int(follow(events)[0]=='Open')))
    with tempfile.TemporaryDirectory() as work:
        binary = Path(work)/'gate'
        subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Wextra','-Werror',
                        '-I',str(root/'Repetier'),'-x','c++','-','-o',str(binary)],
                       input=PROBE,text=True,check=True)
        subprocess.run([binary],input='\n'.join(rows)+'\n',text=True,check=True)
    return dict(gateChecks=len(rows),offsetChecks=301*300*2)


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--host':
        print('WAIT_MESH_GATE_HOST',host(Path(sys.argv[2])))
    else:
        unittest.main()
