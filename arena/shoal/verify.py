# Copyright (c) 2027 Athena Decision Systems SAS.
import random
from .shoal import masses,select
from .duel import pair,low_priority
from hearts.cards import INDEX

def verify():
    low_priority()
    rng=random.Random(44)
    for _ in range(500):
        counts=[0]*4
        for i in range(128):
            counts[rng.randrange(4)]+=1
        if rng.random()<.5:
            counts[0]+=counts[2]
            counts[2]=0
        w=masses(counts,[rng.random(),rng.random()])
        assert abs(sum(w)-1)<1e-10
        assert all(x>=0 and (n or not x) for x,n in zip(w,counts))
    worlds=[(1<<INDEX['SQ'] | (i%2) | ((i%3)<<13),0,0) for i in range(128)]
    v=dict(history=[],passed=[],received=[])
    a=select(v,'CD',worlds,48,123)
    assert a==select(v,'CD',worlds,48,123) and len(a)==48 and all(x in worlds for x in a)
    rows=[pair(i) for i in range(811,815)]
    assert rows==[pair(i) for i in range(811,815)]
    print('Checks passed',rows)

if __name__=='__main__':
    verify()
