"""X44 code identity across CI-only changes, including actual powered admission."""
import json
import sys
from unittest.mock import patch
from zipfile import ZipFile

from parallel.d import recheck

# (commit, Arduino/Native, costs/clock). Each digest pins one complete ZIP.
INPUTS = {
    '3005': (
        '25b4c05f56cc565847e700b24ff268916e51787f',
        ('c0ececdb8568327de6972c4ee974e52b0837607b796666a97606d966b8f9aaa4',
         '521aa5b8dd6c84c80913ad745515a6343512774cb1fcbb315e06403b652d724e'),
        ('8c53be5dd86d6fbbf17acb1f709b32f4e4befa3f673841df582ca54405ab71f7',
         '39e379e877ab1ed5b0b51737ed001a894bad4e6d0c705ae7777d005bffb1057a')),
    '3004': (
        '40a98a217828e93f432119ed5cdaab15132be397',
        ('05594bf661c809a6363dec737b05e9ec413be64c78ff79203fee709ff2920cee',
         '667df5032581229778ecfe813cbf85c7c1dfb5241646e8c7fc4bfee4844c6baf'),
        ('c08f28c53120bf156979d6e0f10ef213685e1c967df9433fba4cbeb01652373a',
         '7e83893ae22d9790d9f516d968294062e2b23f9c8108c56329d69a2f43f6cd08')),
}


def check(number,old,oldnative,arduino,native,costs,clock):
    sha,pins,simulation = INPUTS[number]
    with patch.multiple(recheck,SHA=sha,PINS=pins,SIMULATION=simulation):
        result = recheck.check(old,oldnative,arduino,native,costs,clock)
    with ZipFile(arduino) as z:
        lines = z.read('task0032/linked-advance-debt.log').decode().splitlines()
        tag = 'Mesh fault admission '+recheck.BOARD+' '
        admitted = [s.removeprefix(tag) for s in lines if s.startswith(tag)]
        assert admitted==['M112 early 9926','sticky-FE early 25610',
                          'M112 early 5738','M112 early 5863',
                          'sticky-FE early 14865','sticky-FE early 15245']
        completed = sorted(s.split()[0] for s in lines
                           if ' 48 linked debt boundary/retry cases elapsed_seconds=' in s)
        assert recheck.BOARD in completed
    return dict(result,admissions=admitted,boardJobs=completed)


if __name__ == '__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
