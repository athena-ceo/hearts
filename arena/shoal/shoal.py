# Copyright (c) 2027 Athena Decision Systems SAS.
"""Native research player for standard Hearts. Requires the house v9 source."""
import bisect
import random

from hearts.cards import INDEX
from hearts.players.belief import cards_of, guesses, seen_from
from hearts.players.rivals import BolderSearch
from hearts.players.network import shared_weights
from hearts.players.belief import shared_belief
from .table import RESIDUAL

Q = 1 << INDEX['SQ']
CUTS = (1,4,10,20,40,70,100,125,128)


def minors(v):
    history = v.get('history') or []
    if (v.get('variant') or v['trick']['cards'] or not 1 <= len(history) <= 4
            or 'SQ' in v['hand'] or any('SQ' in t['cards'] for t in history)):
        return ''
    suits = {c[0] for c in v['legal']}
    return ''.join(s for s in 'CD' if s in suits) if len(suits)>1 else ''


def masses(counts, targets):
    """Three alternations of proportional fitting, then cap and normalize."""
    weights = [n/128 for n in counts]
    for _ in range(3):
        for j,target in enumerate(targets):
            bit = 1<<j
            prob = sum(w for k,w in enumerate(weights) if k & bit)
            if 0 < prob < 1:
                for k in range(len(weights)):
                    weights[k] *= target/prob if k & bit else (1-target)/(1-prob)
    weights = [min(3*n/128,w) for n,w in zip(counts,weights)]
    total = sum(weights)
    return [w/total for w in weights] if total else [n/128 for n in counts]


def select(v, suits, worlds, n, seed):
    masks = [8191 << (13*'CD'.index(s)) for s in suits]
    groups = [[] for _ in range(1<<len(suits))]
    for world in worlds:
        hand = next(a for a in world if a & Q)
        tag = sum(1<<j for j,m in enumerate(masks) if not hand & m)
        groups[tag].append(world)
    counts = list(map(len,groups))
    targets = []
    for j,s in enumerate(suits):
        k = sum(c for tag,c in enumerate(counts) if tag & (1<<j))
        key = (bisect.bisect_right(CUTS,k), min(2,sum(t['cards'][0][0]==s for t in v['history'])),
               'SQ' in v['passed'], any(c[0]==s for c in v['received']))
        offset = RESIDUAL.get(key,0.) if 0<k<128 else 0.
        targets.append(min(1.,max(0.,k/128+offset)))
    # Randomize order before the search narrows the candidate list at eight.
    rng = random.Random(seed ^ 0x51A7)
    start = rng.random()
    chosen = []
    cumulative = 0.
    for group,w in zip(groups,masses(counts,targets)):
        if not group or not w:
            continue
        end = cumulative+w
        while len(chosen)<n and (len(chosen)+start)/n < end:
            pos = ((len(chosen)+start)/n-cumulative)/w
            chosen.append(group[min(len(group)-1,int(pos*len(group)))])
        cumulative = end
    assert len(chosen)==n
    rng.shuffle(chosen)
    return chosen


class Shoal(BolderSearch):
    def play(self,v):
        # House search starts on trick 3. Open it one trick earlier only
        # for eligible leads. Restore defaults even on exceptions.
        old = self.tricks
        if len(v.get('history') or [])==1 and minors(v):
            self.tricks = (1,old[1])
        try:
            return super().play(v)
        finally:
            self.tricks = old

    def dealer(self,view,inference,rng,allowance):
        suits = minors(view)
        if not suits or allowance<32:
            return super().dealer(view,inference,rng,allowance)
        self.seated = None
        me = view['seat']
        networks = self.networks()
        chances = {s:self.chances(s) for s in range(1,5) if s!=me}
        seed = rng.getrandbits(64)
        worlds = guesses(inference,self.belief.chances(*seen_from(view)),128,seed)
        deals = iter(select(view,suits,worlds,self.most_deals(view),seed))
        def draw():
            self.seated = {s:rng.choices(networks,c)[0] for s,c in chances.items()}
            return cards_of(next(deals))
        return draw,32  # call-equivalent reservation, pending runner measurement


def make(name='Shoal'):
    return Shoal(name,belief=shared_belief('BELIEF-5'),weights=shared_weights('HEARTSNET-2'),
                 omnibus=shared_weights('HEARTSNET-2-OMNIBUS'),per_move=4200,per_deal=20400,
                 every_deal=True,margin=.02,tricks=(2,12),leads=True,late=7,late_deals=200)
