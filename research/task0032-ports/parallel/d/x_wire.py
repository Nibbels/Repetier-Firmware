"""Finite outstanding wire prefixes at the last open CLI of a productive X step."""
import json
from parallel.d import grant_grid

# Recomputed by x_work on the X44 pair #3002/#1438.
PRICES = dict(throughProbe=dict(base=794,extra=870,lead=763),
              productive=dict(base=932,extra=1008,lead=901),
              compa=121,withX=680)


def bound(n,m,*,kind='any',productive=True,first_a=False,previous=0,fg=6698):
    """x+g through which >=m ends strictly after TX are impossible."""
    if (any(type(i) is not int or i<0 for i in (n,m,previous,fg)) or not 1<=m<=n
            or type(productive) is not bool or type(first_a) is not bool
            or kind not in ('any','base','extra','lead')):
        raise ValueError('bad X cut')
    starts = PRICES['productive' if productive else 'throughProbe']
    work = starts[kind] if kind!='any' else min(starts.values())
    work += previous*PRICES['withX'] + first_a*PRICES['compa']
    # grant_grid includes an idle cut by default. Replace, never stack prefixes.
    return grant_grid.bound(n,m,fg=fg+work-grant_grid.MIN['prefix'])


def check():
    if not __debug__:
        raise ValueError('assertions required')
    rows = {f'{p}/{a}/{r}':[bound(16,m,productive=p,first_a=a,previous=r)
                           for m in (3,2,1)]
            for p,a,r in ((False,False,0),(True,False,0),(True,True,0),
                          (True,False,1),(True,False,2))}
    assert [row[0]['through'] for row in rows.values()]==[671,809,930,1489,2169]
    return dict(rows=rows,conditional=True,runHistory=False,releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(),sort_keys=True))
