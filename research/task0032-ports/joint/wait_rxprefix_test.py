from hashlib import sha256
import unittest
from unittest.mock import patch

from joint import wait_rxprefix as proof


class Prefix(unittest.TestCase):
    def setUp(self):
        self.paths = {'idle-early':dict(slots=[[165,165],[166,166],[167,167]]),
                      'resume-denied':dict(slots=[[528,531]],reti=1010),
                      'resume-pulse':dict(slots=[[628,640]],reti=1119)}
        self.fg = proof.pair.FG

    def test_middle(self):
        self.assertEqual(proof.middle(self.paths,62,24,self.fg),
                         dict(lastSlot=35645,reti=36124,age=1274))
        for cost,count,fg in [(61,24,self.fg),(62,23,self.fg),(62,24,(208,210,218))]:
            self.assertRaises(ValueError,proof.middle,self.paths,cost,count,fg)

    def test_changed_slot(self):
        self.paths['idle-early']['slots'][2][1] = 173
        self.assertRaises(AssertionError,proof.middle,self.paths,62,24,self.fg)
        self.paths['idle-early']['slots'][2][1] = 167
        self.paths['resume-pulse']['reti'] = 1125
        self.assertRaises(AssertionError,proof.middle,self.paths,62,24,self.fg)

    def test_evidence(self):
        line = b'WAIT_RXENQUEUE {"jog": 255}\n'
        with patch.dict(proof.PINS,planner=sha256(line).hexdigest()):
            self.assertEqual(proof.accept('planner',b'prefix\n'+line+b'end\n'),{'jog':255})
            for bad in (b'',line+line,line[:-1],line.replace(b'255',b'254')):
                self.assertRaises(ValueError,proof.accept,'planner',bad)
            self.assertRaises(ValueError,proof.accept,'enqueue',line)

    def test_scope(self):
        self.assertRaises(ValueError,proof.summarize,{})
        rows = dict.fromkeys(proof.PINS,dict(conditional=True,releaseProof=False,build=2995))
        rows['phase'] = dict(rows['phase'],build=3000)
        self.assertRaises(ValueError,proof.summarize,rows)
        rows['phase'] = dict(rows['phase'],build=2995,releaseProof=True)
        self.assertRaises(ValueError,proof.summarize,rows)

    def test_publication(self):
        data = dict(at56=811,shared=dict(inside=1134,foreground=1101),
                    at58=dict(done=1117,overflow=dict(resume=1268),publication=dict(resume=1248)))
        self.assertEqual(proof.publication(data,{'age':1274},[489,493]),
                         {56:1130,57:1270,58:1264})
        data['at58']['done'] = 1266
        self.assertEqual(proof.publication(data,{'age':1274},[489,493])[58],1266)
        self.assertRaises(ValueError,proof.publication,data,{'age':1274},[489,517])

    def test_single_boot(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from joint import wait_rxpins as pins
        seed = object()
        def sweep(observe):
            observe(seed)
            return {'paths':73728}
        def encode(k,row):
            return k.encode()
        with TemporaryDirectory() as tmp, patch.object(pins,'run',sweep), \
                patch.object(proof,'seeds',return_value=dict(planner={},txseed={},cut={})) as observe, \
                patch.object(proof,'encode',encode):
            folder = Path(tmp)
            proof.capture(folder)
            observe.assert_called_once_with(seed)
            self.assertEqual({p.stem for p in folder.iterdir()},{'pins','planner','cut','txseed'})
            self.assertRaises(FileExistsError,proof.capture,folder)
