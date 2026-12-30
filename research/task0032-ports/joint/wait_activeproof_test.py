"""Offline checks for the integration driver, without loading ELF archives."""
from hashlib import sha256
import json
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activeproof as proof


def sample(name, **changes):
    data = dict(conditional=True,physicalAcceptance=False,releaseProof=False,
                unconditionalPairReduction=0)
    if name=='loss':
        data['simulated'] = [[0],[200],[275],[500]]
    else:
        data['runHistory'] = False
    data.update(changes)
    label = '' if name in proof.PLAIN else 'WAIT_ACTIVE'+name.upper()+' '
    return (label+json.dumps(data,sort_keys=True)+'\n').encode()


class Integration(TestCase):
    def test_routing(self):
        images = ['2995','1431','3000','1436']
        path = proof.inputs('src',images,'obs','sketch')
        self.assertEqual(set(path),set(proof.PINS)-{'pair'})
        self.assertEqual(path['first'],['src',*images,'--jobs','1'])
        self.assertEqual(path['images'],images)
        self.assertEqual(path['grid'],[])
        self.assertEqual(path['loss'],['src','2995','obs'])
        for key in ('direct','poll','replay'):
            self.assertEqual(path[key],['src','2995','sketch'])
        with self.assertRaises(ValueError):
            proof.inputs('src',images[1:],'obs','sketch')

    def test_complete_lines(self):
        for name in proof.PINS:
            line = sample(name)
            with patch.dict(proof.PINS,{name:sha256(line).hexdigest()}):
                self.assertTrue(proof.accept(name,line)['conditional'])
                for bad in (line[:-1],line[:-1]+b'\r\n',line+b'\n',None):
                    with self.assertRaises(ValueError):
                        proof.accept(name,bad)
        with self.assertRaises(ValueError):
            proof.summarize({})

    def test_scope_and_labels_even_with_new_digest(self):
        for name,line in [('first',sample('first',runHistory=True)),
                          ('lease',sample('direct')),
                          ('direct',sample('direct',physicalAcceptance=True)),
                          ('grid',sample('grid',releaseProof=True)),
                          ('pair',sample('pair',unconditionalPairReduction=2)),
                          ('loss',sample('loss',simulated=[[0],[200],[500]])),
                          ('loss',sample('loss',runHistory=False))]:
            with patch.dict(proof.PINS,{name:sha256(line).hexdigest()}):
                with self.assertRaises(ValueError):
                    proof.accept(name,line)

    def test_worker_limit(self):
        for n in (False,0,5,1.5):
            with self.assertRaises(ValueError):
                proof.run(None,[None]*4,None,None,n)
