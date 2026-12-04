"""Upper elapsed clocks for ONE selected group-one Timer1 queue invocation."""
import argparse
import hashlib
import json
import runpy
import sys
from pathlib import Path
from zipfile import ZipFile

from pwm_spacing import suffix, controls


def sha(data):
    return hashlib.sha256(data).hexdigest()


def budget(irq, window, advance_services, finite):
    # An ordinary Timer1 invocation admits nested handlers, no foreground.
    wire = finite['uart_wire_envelope'](window)
    charges = finite['ledger'](irq, window, wire['rx'], wire['tx'], wire['empty'],
                               lease_expiries=1, foreground_cycles=0)
    assert set(charges['unknownDemand']) == {'advance', 'motionTimer1'}
    costs = dict(charges['knownConditionalUpperCycles'])
    # An extra whole COMPB vector covers the additional boundary equality in
    # the relaxed, arbitrary-late OCR0B progression in the accompanying proof.
    entry = finite['ENTRY']
    pwm = irq['22']
    costs['pwm'] += pwm['ownCpuBodyCycles'] + entry
    costs['advance'] = advance_services * (irq['21']['ownCpuBodyCycles'] + entry)
    motion = irq['17']['conditionalOwnCpuBudget']
    assert motion['closedConditionalGraph'] and motion['completedSlotBound']['maximumCompletedSlots'] == 1
    costs['motionTimer1'] = motion['bodyUpperCyclesByAssumedMaxGroup']['1'] + entry
    return costs


def bound(irq, potential, finite):
    clocks = 1
    iterations = []
    while clocks <= 1000000:
        costs = budget(irq, clocks, potential, finite)
        charged = sum(costs.values())
        iterations.append([clocks, charged])
        if charged <= clocks:
            return dict(wallUpper=clocks, charges=costs, iterations=iterations)
        clocks = charged
    raise ValueError('No cover for these envelope inputs')


def analyze(source, archive, envelope_path):
    sys.path.insert(0, str(source/'tools/task0032'))
    finite = runpy.run_path(str(source/'tools/task0032/finite-window-demand.py'))
    from advance_arrival import service_budget
    manifest = json.loads(envelope_path.read_bytes())
    cases = []
    with ZipFile(archive) as z:
        def report(name):
            return json.loads(z.read(name))
        meta = report('summary.json')
        irq_report = report('task0032/irq-cpu.json')
        admission = report('task0032/e-service-admission.json')
        assert not meta['failures'] and meta['sha'] == irq_report['testedMerge'] == admission['testedMerge']
        board = 'RF2000'
        image = sha(z.read(board+'/build/Repetier.ino.elf'))
        irq = irq_report['boards'][board]
        assert image == meta['targets'][board]['elf_sha256'] == irq['17']['conditionalOwnCpuBudget']['elfSha256']
        assert set(irq) == {'17','21','22','23','25','26','32'}
        for key, row in irq.items():
            if key != '17':
                assert not row['unresolvedOwnCpuCycles'] and not row['interruptOpenSites']
        phase = irq['22']['eventCostDiagnostic']['phaseAndRearmDiagnostic']
        pwm_suffix = suffix(source, archive, board, phase)
        source_digests = {}
        for name in ('StepExecutor.cpp', 'ExtrusionOutput.h', 'HAL.cpp', 'HAL.h', 'PhysicalEClock.h'):
            line, raw = z.read(board+'/build/sketch/'+name).split(b'\n', 1)
            assert line.startswith(b'#line 1 ') and raw == (source/'Repetier'/name).read_bytes()
            source_digests[name] = sha(raw)
        # Caller-reviewed normal queue path and physical owner semantics.
        assert source_digests == SOURCE
        period = admission['boards'][board]['periodTicks']
        assert period == 36
        for c in manifest['qualifiedUnderDeclaredPremises']:
            assert c['sha'] == meta['sha'] and c['elfSha256'] == image
            for ecmp in (False, True):
                rows = c['regularFadeManifestFamily'] if ecmp else c
                max_debt = max(abs(x) for x in rows['targetMinusPhysicalSteps'])
                lead = c['maximumAdmittedLeadSteps']
                # One primary slot, at most 1 nominal, optional 1 ECMP, and
                # one lead replacement in [0,lead]; no foreground mutation.
                base = 2 if ecmp else 1
                invocations = service_budget(max_debt, base+lead, base+1, period)
                result = bound(irq, invocations, finite)
                cases.append(dict(commands=c['sourceCommands'], optionalForwardECMP=ecmp,
                                  entryDebtMagnitudeAtMost=max_debt, maximumAbsoluteLeadChange=lead,
                                  compareAInvocationsUpper=invocations, **result))
    return dict(commit=meta['sha'], board=board, elfSha256=image,
                canonicalSha256=sha(archive.read_bytes()), manifestReportSha256=sha(envelope_path.read_bytes()),
                source=source_digests, pwmSuffixMinimumClocks=pwm_suffix, pwmControls=controls(),
                cases=cases, releaseProof=False)


SOURCE = {
    "StepExecutor.cpp": "ae20e61f8cc52d3e9b690728b344949816d7d340b69216e3c03c9ca3ef91e795",
    "ExtrusionOutput.h": "4fbb352094b4b40d866ff4cfc0b0266c03d62dffac41245facd65c6f69f01d92",
    "HAL.cpp": "3057a2443746ee6f1188610de7a38a87bfdbddf828b0de6ec0af56a0cdeb260d",
    "HAL.h": "d04ebcddd22eba5a809d817db9edae6db4e716426321d7bf1db9f91fd32bd2dc",
    "PhysicalEClock.h": "f447f1b6dc4189d4bbe3efcf36b2c488cd79ae1694802bf4f8d7eab59b9e64f1"
}
if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('archive',type=Path)
    p.add_argument('manifest',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    args.output.write_text(json.dumps(analyze(args.source,args.archive,args.manifest),indent=2)+'\n')
