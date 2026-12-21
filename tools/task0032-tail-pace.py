"""Observe a rate ceiling tied to the adjustable tail on the 59885aba host.

Arguments CHECKOUT POLICY SUITE. Place task0032-pace-edges.py next to
this script or supply --edges PATH. Each invocation creates a temporary
overlay and runs edges, phases or the unchanged mixed_refill checks.
Use ramp-16 witness to compare repeat eligibility against control
at G1 number 30 in the 64 ms, Advance 20, rotation 2 block phase.
Use pair-16 to keep the preceding primary limit when the last published
unpaired move has the same length and its speed falls in the allowable
range from the original ceiling to the raised one. This is only a hint.
All actual checks inside storeRepeat are unchanged.
Use ref for the original sources and control for the same recording
without a change in rate. All modes preserve the rate observation
window, paceShortMove, path, feed, axes, acceleration and brake policy.

One unit means strictly more than 1/128 s at a move's prepared ceiling.
Four units must still be beyond the two protected physical slots and on
the same side of all previous zero entries and task boundaries. Use a
confidence counter up to eight, reset when the condition stops holding
at publication. Recheck the depth on the next preparation. For k accepted
steps of the ramp add floor(base * k / (8 * denominator)) to the
existing ceiling, with the denominator given by the policy suffix.
boost-8 applies it below 14 slots. ramp-8 and ramp-16 additionally cap
the progression at 2, 4 and 6 steps at depths 11, 12 and 13, respectively,
and leave all other depths unchanged. plain uses that same depth ramp
without the time or confidence condition. mid-16 widens the ramp to
depths 7..13. Tests use synthetic X motion. This is a consumption study,
not an implementation of real-time snapshots or a hardware test.
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import runpy
import json
import subprocess
import sys
import tempfile
from unittest.mock import patch


POLICIES = ('ref','control','boost-8','ramp-8','ramp-16','ramp-32','ramp-64','plain','mid-16','pair-16')
FIXTURE = {
    'Repetier/MoveQueue.cpp':'326e0e693f30a2067e45eb2c3ea0b6d23fb4a4e4e095a0b2ff8ad3190241c3f2',
    'research/task0044-lookahead/mixed_refill.py':'dde64416e708cb94249f047a10eefb0d0473f53ff30d0c565cbd2666ee3c28b9',
    'research/task0044-lookahead/trace_replay.py':'1b3c8a7d6eed138bb91038b3d7bef55946cb473547c7f74b5264a4e1dd0255b0',
    'research/task0044-lookahead/trace_replay.inc':'9369f06fe718f54496c584181c8db99d3c18cae7b7be020c90e1d1b713396de0',
    'tests/start-line-motion.py':'208ad7c181e13b74759f2aad98d6b2daf47c6354ea11bf816215aa9d3c65a447',
    'tests/pause-sense-offset.py':'bd9a85de765a6a59e911e9548714a604b3f73b183b8e9f743e4f71bbeb8fc76a',
}


DIGESTS = {
    'MotionPlanner.cpp': 'f605ae95aa912cde195acbcc2383363effb0e1079dcee3e321e328f9607efbcf',
    'MotionPlanner.h': '05454681f1cd5f4b0b7adb5a03550fa9651926adc3eb6ab5967759196a53e99f',
    'Motion.cpp': '390811aea5fe43102e79ebc21e60ac56ab05e33e9cd2eff8dd8c21a779a02ccd',
    'MoveQueue.h': '702a04fb329996669a4a19ca6632f64d2801f6771e5edde75d9485a2ba3eff70',
}


def change(text, key, item):
    assert text.count(key)==1, key
    return text.replace(key, item)


PUBLISH = '''    const bool repeat=ordinaryHost && queue.storeRepeat();
    if (!repeat && !queue.publish(true))
        return QueueMoveResult::Rejected;
    MotionPlanner::trackTail(*p,repeat);'''

HEADER = '''    static void forgetTail();
    static void trackTail(const PrintLine& move, bool repeat);'''

COMMON = r'''
// Diagnostic only. The first two physical slots are never credited.
// One token is strictly more than 1/128 s of nominal time at vMax.
struct TailCredit {
    uint8_t age[4], confidence;
    bool enough(uint8_t depth) const {
        return age[3] && depth>=age[3]+2;
    }
    void accept(uint32_t n,uint16_t v,bool joined,bool repeat,uint8_t depth) {
        assert(v && v<=31250 && n && (!repeat || joined));
        if (!joined) *this=TailCredit{};
        const uint8_t add=n>(v>>5) ? 4 : n>uint16_t((v+(v>>1))>>6) ? 3 :
            n>(v>>6) ? 2 : n>(v>>7);
        for (int i=3;i>=0;--i) {
            uint8_t d=1;
            if (i>=add) {
                d=age[i-add];
                if (d && !repeat) ++d;
                if (d>MoveQueue::capacity-2) d=0;
            }
            age[i]=d;
        }
        if (enough(depth)) {
            if (confidence<8) ++confidence;
        } else confidence=0;
    }
    uint16_t adjust(uint16_t measured,uint16_t n,uint8_t q,uint16_t current) const {
        const uint16_t base=RMath::max(measured,uint16_t(n*8U));
        const uint8_t strength=enough(q) ? confidence : 0;
        uint16_t limit=current;
        (void)base;
        (void)strength;
        @policy@
        assert(limit && limit<=base+base/8 && limit>=base-base/8);
        return limit;
    }
} credit;
}

void MotionPlanner::forgetTail() { credit=TailCredit{}; }

void MotionPlanner::trackTail(const PrintLine& m, bool repeat) {
    if (!(m.joinFlags & FLAG_JOIN_HOST) || m.primaryAxis>Y_AXIS || (m.dir & (16<<Z_AXIS))) {
        forgetTail();
        return;
    }
    credit.accept(m.delta[m.primaryAxis],m.stepProfile.vMax,m.stepProfile.vStart!=0,
                  repeat,PrintLine::queue.count());
}
'''


def certificate(name):
    if name=='pair-16':
        code=certificate('ramp-16')
        code=change(code,'uint8_t age[4], confidence;', '''uint8_t age[4], confidence;
    uint8_t priorN;
    uint16_t priorV;''')
        code=change(code,'if (enough(depth)) {','''priorN=!repeat && n<=64 ? n : 0;
        priorV=v;
        if (enough(depth)) {''')
        return change(code,'        assert(limit &&','''        if (limit>current && n==priorN && priorV<limit && priorV>=current) limit=priorV;
        assert(limit &&''')
    if name=='control':
        return COMMON.replace('@policy@','')
    mode, ratio = ('ramp','8') if name=='plain' else name.split('-')
    code={
        'boost':'if (q<14) limit+=uint32_t(base)*strength/(@d@*8);',
        'ramp':'if (q>10 && q<14) limit+=uint32_t(base)*RMath::min(strength,uint8_t(2*(q-10)))/(@d@*8);',
        'mid':'if (q>6 && q<14) limit+=uint32_t(base)*RMath::min(strength,uint8_t(q-6))/(@d@*8);',
    }[mode]
    text=COMMON.replace('@policy@',code.replace('@d@',ratio))
    if name=='plain':
        return change(text,'=enough(q) ? confidence : 0;','=8;')
    return text


def overlay(src,name,mode):
    if name=='MotionPlanner.h':
        return change(src,'public:', 'public:\n'+HEADER)
    if name=='MoveQueue.h':
        src=change(src,'#include "Motion.h"','#include "Motion.h"\n#include "MotionPlanner.h"')
        for s in ('    void clear() {','    void publishTask(QueueTask task) {'):
            src=change(src,s,s+'\n        MotionPlanner::forgetTail();')
        return src
    if name=='Motion.cpp':
        src=change(src,'void PrintLine::publishWarmup() {','void PrintLine::publishWarmup() {\n    MotionPlanner::forgetTail();')
        return change(src,'''    if ((!ordinaryHost || !queue.storeRepeat()) && !queue.publish(true))
        return QueueMoveResult::Rejected;''',PUBLISH)
    assert name=='MotionPlanner.cpp'
    src=change(src,'} supply;\n}', '} supply;\n'+certificate(mode))
    key='        refill=supply.ceiling(uint16_t(primarySteps),queuedEntries);'
    return change(src,key,key+'''
    if (refill) refill=credit.adjust(supply.rate,uint16_t(primarySteps),queuedEntries,refill);''')


def install(base,folder,name):
    for path,digest in FIXTURE.items():
        assert sha256((base/path).read_bytes()).hexdigest()==digest,path
    for path,digest in DIGESTS.items():
        assert sha256((base/'Repetier'/path).read_bytes()).hexdigest()==digest,path
    if name=='ref':
        return base
    (folder/'Repetier').mkdir()
    for d in ('tests','research'):
        (folder/d).symlink_to(base/d)
    for p in (base/'Repetier').iterdir():
        dst=folder/'Repetier'/p.name
        if p.name in DIGESTS:
            dst.write_text(overlay(p.read_text(),p.name,name))
        else:
            dst.symlink_to(p)
    return folder


def mixed(base,target):
    suite=base/'research/task0044-lookahead'
    sys.path.insert(0,str(suite))
    import trace_replay
    run=runpy.run_path(str(suite/'mixed_refill.py'))
    def observe(*args,**kw):
        raw=trace_replay.replay(*args,**kw)
        print('\n'.join(line for line in raw.splitlines() if line.startswith('timed ')),flush=True)
        return raw
    with patch.object(trace_replay,'ROOT',target):
        run['main'].__globals__['replay']=observe
        run['main']()



def witness(base,target,mode,edgefile):
    """Trace one unmodified phase, including the original repeat admission predicates."""
    assert mode in ('control','ramp-16') and target!=base
    edge=runpy.run_path(str(edgefile))
    key=('blocks',20,3600,4000,2,64000,2)
    lengths=dict(edge['phases']())[key]
    path=target/'Repetier/MotionPlanner.cpp'
    src=path.read_text()
    src=change(src,'struct TailCredit {','static unsigned probeOld,probeNew,probeConfidence,probeGate;\nstruct TailCredit {')
    anchor='        return limit;\n    }\n} credit;'
    src=change(src,anchor,'        probeOld=current; probeNew=limit; probeConfidence=confidence;probeGate=enough(q);\n'+anchor)
    anchor='    credit.accept(m.delta[m.primaryAxis]'
    src=change(src,anchor,r'''    std::printf("admit %u %u %u %u %u %u %u %u %u %u %u %u\n",
            unsigned(HAL::timeInMilliseconds()), unsigned(m.delta[m.primaryAxis]),
            unsigned(PrintLine::queue.count()-!repeat),unsigned(m.stepProfile.vStart),
            unsigned(m.stepProfile.vMax),unsigned(repeat),probeOld,probeNew,
            probeConfidence,probeGate,unsigned(supply.rate),unsigned(PrintLine::queue.count()));
    probeOld=probeNew=probeConfidence=probeGate=0;
'''+anchor)
    path.write_text(src)
    # Copy the read-only queue implementation locally before adding probes.
    # Preserve the actual short-circuit test and the final locked recheck.
    path=target/'Repetier/MoveQueue.cpp'
    assert path.is_symlink()
    src=path.read_text()
    path.unlink()
    anchor='bool MoveQueue::storeRepeat() {'
    src=change(src,anchor,anchor+'\n    static unsigned attempt=0; ++attempt;')
    anchor='    const PrintLine& b=writeSlot();'
    predicate=src.split(anchor,1)[1].split('if (',1)[1].split(') return false;',1)[0]
    terms=[t.strip() for t in predicate.split('||')]
    assert len(terms)==15
    expressions=',\n            '.join('unsigned(bool('+term+'))' for term in terms)
    probe=r'''
    if (attempt==30) {
        assert(count_>=3 && !Printer::printJob.machineFaulted());
        std::printf("pair %u %u %u @terms@\n",unsigned(count_),
            unsigned(a.stepProfile.vMax),unsigned(b.stepProfile.vMax),
            @expressions@);
    }'''
    src=change(src,anchor,anchor+probe.replace('@terms@',' '.join(['%u']*len(terms))).replace('@expressions@',expressions))
    path.write_text(src)
    raw=edge['execute'](target,base,[edge['stimulus'](key,lengths)])
    def records(tag):
        return [list(map(int,l.split()[1:])) for l in raw.splitlines() if l.startswith(tag+' ')]
    pair,=records('pair')
    timed,=records('timed')
    moves=records('admit')
    edges=records('edge')
    assert [r[0] for r in edges]==list(range(1,3841))
    row=edge['audit'](key,lengths,[r[1] for r in edges],[r[2] for r in edges],timed)
    assert [m[1] for m in moves]==lengths
    assert moves[28]==[1035,32,10,258,259,0,259,259,8,1,296,11]
    ramp=mode=='ramp-16'
    maximum=263 if ramp else 259
    assert moves[29]==[1039,32,11,259,maximum,int(not ramp),259,maximum,8,1,296,11+int(ramp)]
    assert moves[30][2]==10+int(ramp)
    assert pair[:3]==[11,259,maximum] and len(pair)==3+len(terms)
    failed=[t for t,v in zip(terms,pair[3:]) if v]
    expected=['a.stepProfile.vMax!=b.stepProfile.vMax',
              'memcmp(&a.lookahead,&b.lookahead,sizeof(a.lookahead))','a.fullSpeed!=b.fullSpeed']
    assert failed==(expected if ramp else []),failed
    stops=[x for x,_,v in edges if not v and 768<=x<=3072]
    assert stops==([2928,2992,3024,3056] if ramp else [3056])
    assert timed==([3840,258,7,6,33,667338,141678332] if ramp else [3840,258,6,6,30,751338,136847921])
    report=dict(policy=mode,attempt=30,ms=moves[29][0],steps=moves[29][1],
                          rate=moves[29][10],depth=pair[0],maximum=pair[1:3],failed=failed,
                          repeat=bool(moves[29][5]),depthAfter=moves[29][11],nextDepth=moves[30][2],
                          innerZeroAt=stops)
    return moves,report,row


def compare_witness(base,ramp,edgefile):
    with tempfile.TemporaryDirectory() as work:
        control=install(base,Path(work),'control')
        results=[witness(base,control,'control',edgefile),witness(base,ramp,'ramp-16',edgefile)]
    a,b=(result[0] for result in results)
    assert a[:29]==b[:29]
    assert [m[10] for m in a[:87]]==[m[10] for m in b[:87]]
    assert (a[87][10],b[87][10])==(438,494)
    print(json.dumps(dict(firstAdmissionDifference=30,firstMeasuredRateDifference=88,
                          measuredRates=[a[87][10],b[87][10]]),sort_keys=True))
    for _,report,row in results:
        print(json.dumps(report,sort_keys=True))
        print(json.dumps(row,sort_keys=True))


def execute(args):
    base=args.checkout.resolve()
    with tempfile.TemporaryDirectory() as work:
        target=install(base,Path(work),args.policy)
        if args.suite=='mixed':
            mixed(base,target)
        else:
            edges=args.edges.resolve()
            assert sha256(edges.read_bytes()).hexdigest()=='6dd1850eb3bf02495a472379f677a5501a2a5291a7de7532aa442d4c15ed39cf'
            if args.suite=='witness':
                assert args.policy=='ramp-16', 'use ramp-16 for the paired witness'
                return compare_witness(base,target,edges)
            flags=['--phases'] if args.suite=='phases' else []
            subprocess.run([sys.executable,'-B',edges,target,'--fixture',base,*flags],check=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    sys.dont_write_bytecode=True
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('checkout',type=Path)
    parser.add_argument('policy',choices=POLICIES)
    parser.add_argument('suite',choices=('edges','phases','mixed','witness'))
    parser.add_argument('--edges',type=Path,default=Path(__file__).with_name('task0032-pace-edges.py'))
    execute(parser.parse_args())
