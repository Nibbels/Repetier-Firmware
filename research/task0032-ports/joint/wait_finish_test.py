"""One set of sites and compatible timer and wire limits on each projection."""
from copy import deepcopy
from unittest import TestCase

from joint import wait_finish as w


def example():
    data = dict(models=[],broad={},pulse=w.parent.run.wait_window.pulse())
    checks = {}
    z,pre,cli = map(hex,(w.s.Z,w.direct.IN,w.direct.CLI))
    stops = dict.fromkeys(map(hex,w.s.stop.STOPS))
    pcs = [hex(w.s.SET),pre,cli,*stops]
    for tx,fees in [(74,(730,754,756)),(84,(719,))]:
        key = str(tx)
        data['models'].append(dict(model=['broad',tx,1],directAndFaultBounds=[0,0],
                                   remaining=[[z,pc] for pc in pcs],waitingAndFaultBounds=[5,50980]))
        data['broad'][key] = dict(afterStopAndIN=[hex(w.s.SET),cli],
            terminal=[[pc,v,dict(timer=1532,third=1482)] for pc in (pre,cli) for v in fees],
            residual=dict(byForeground=dict.fromkeys(pcs),remaining=[5,41146 if tx==84 else 41106]))
        rows = {pc:dict(timer=1499,third=1870 if pc in (pre,cli) else 1448) for pc in pcs}
        checks[key] = dict(direct=dict(tx=tx,allFive=dict(
            timer=1415+tx,third=1786+tx,bySite=rows)),gap=dict(tx=tx,cases=stops),
            settings=dict(tx=tx,regular=[dict(third=1364+tx)]),
            continuous=dict(tx=tx,excludesHeatWait=True,shift=tx-11,timer=1319+tx,third=1269+tx))
    return data,checks


class Finish(TestCase):
    def test_limits(self):
        data,checks = example()
        result = w.coverage(data,checks)
        self.assertEqual(result['qualifiedQueue'],[1532,1482])
        self.assertEqual(result['reports'][1]['allReasons'],[1499,1870])
        self.assertEqual(result['reports'][1]['noHeatWaitQualified'],[1403,1353])
        self.assertEqual(len(result['reports'][1]['addresses']),5)

    def test_incomplete(self):
        for delete in (
            lambda p,c:p['models'][0]['remaining'].pop(),
            lambda p,c:p['models'].pop(),
            lambda p,c:p['broad']['74']['terminal'].pop(),
            lambda p,c:p['broad']['84']['afterStopAndIN'].pop(),
            lambda p,c:c['84']['direct']['allFive']['bySite'].pop('0x27810'),
            lambda p,c:c['74']['gap']['cases'].popitem()):
            p,c = example()
            delete(p,c)
            self.assertRaises(AssertionError,w.coverage,p,c)

    def test_fees(self):
        p,c = example()
        for row,field in [(p['broad']['84']['terminal'][0][2],'timer'),
                          (p['broad']['74']['terminal'][1][2],'third'),
                          (c['84']['direct']['allFive']['bySite']['0x1168a'],'third'),
                          (c['74']['settings'],'tx'),(c['84']['continuous'],'shift'),
                          (c['74']['continuous'],'excludesHeatWait')]:
            saved = deepcopy(row)
            row[field] = 0 if field=='excludesHeatWait' else 2000
            self.assertRaises(AssertionError,w.coverage,p,c)
            row.update(saved)

    def test_jobs(self):
        for jobs in (0,-1,13):
            self.assertRaises(ValueError,w.compute,jobs=jobs)
