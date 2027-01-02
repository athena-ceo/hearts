"""Cross-check labels from future plays."""
import gzip
import json
import sys
from screen import low_priority, paths, observations, read


def labels(game):
    for h in game.hands:
        for i in range(1,5):
            me=h.tricks[i]['leader']
            rest=[(1+(t['leader']-1+j)%4,c) for t in h.tricks[i:] for j,c in enumerate(t['cards'])]
            owner=next((s for s,c in rest if c=='SQ'),None)
            if owner is None or owner==me:
                continue
            legal={c[0] for s,c in rest if s==me}
            if not any(c[0]=='H' for t in h.tricks[:i] for c in t['cards']):
                legal.discard('H')
            if len(legal)>1:
                for suit in sorted(legal & set('CD')):
                    yield int(all(c[0]!=suit for s,c in rest if s==owner))


def check(root):
    low_priority()
    games=rows=0
    for p in paths(root,True):
        with gzip.open(p) as f:
            r=json.load(f)
        if r['rulesId']!='std-1' or r['forfeit'] or not r.get('block'):
            continue
        game=read(r)
        actual=list(observations(game))
        assert [y for _,_,y in actual]==list(labels(game))
        assert all(0<=prob<=1 for _,prob,_ in actual)
        rows+=len(actual)
        games+=1
        if games==20:
            break
    assert games==20 and rows>0
    print('Independent label check passed', games, 'games', rows, 'rows')


if __name__=='__main__':
    check(sys.argv[1])
