# Copyright (c) 2027 Athena Decision Systems SAS.
import copy
import math
import random
import statistics
import sys
import time
from multiprocessing import Pool
from hearts.cards import DECK, DIRECTIONS
from hearts.game import Deal
from hearts.players import make_bot
from hearts.players.search import first_place_value
from .shoal import make, minors
from .screen import low_priority


def baseline():
    return make_bot('network-2-bolder')


def deal_for(seed):
    rng=random.Random(seed)
    while True:
        count=rng.randrange(9)
        scores=[0]*4
        for _ in range(count):
            pts=[0]*4
            pts[rng.randrange(4)]+=13
            for _ in range(13):
                pts[rng.randrange(4)]+=1
            if 26 in pts:
                pts=[0 if x==26 else 26 for x in pts]
            scores=[x+y for x,y in zip(scores,pts)]
            if max(scores)>=100 and scores.count(min(scores))==1:
                break
        else:
            break
    deck=list(DECK)
    rng.shuffle(deck)
    hands=[deck[j:j+13] for j in range(0,52,13)]
    return Deal(hands,DIRECTIONS[count%4],count+1,scores,'adds'),rng.randrange(1,5)


def finish(d,players,me,first):
    d.submit_play(me,first)
    while d.phase=='play':
        s=d.to_play
        d.submit_play(s,players[s-1].card_for(d.view(s)))
    totals=[x+y for x,y in zip(d.totals,d.scores)]
    return first_place_value(totals,me,players[me-1].chance)


def pair(seed):
    d,me=deal_for(seed)
    players=[baseline() for _ in range(4)]
    bot=make()
    for s,p in enumerate(players,1):
        p.give_hand(d.dealt[s-1],s)
        cards=p.pass_out(d.view(s))
        if s==me:
            bot.give_hand(d.dealt[s-1],s)
            assert cards==bot.pass_out(d.view(s))
        if d.direction:
            d.submit_pass(s,cards)
    # No recognition updates until hand end. Pass-in is a no-op in v9.
    eligible=0
    while d.phase=='play':
        s=d.to_play
        v=d.view(s)
        a=players[s-1].card_for(v)
        if s==me:
            eligible+=bool(minors(v))
            b=bot.card_for(v)
            if a!=b:
                assert eligible
                # Save the other players' budgets at the fork. Their choices
                # reset weights and seating at each search, with no recognition
                # during a hand. Copy objects to isolate branches.
                other=[copy.copy(p) for p in players]
                other[me-1]=bot
                ref=finish(copy.deepcopy(d),players,me,a)
                alt=finish(d,other,me,b)
                return eligible,len(v['history'])+1,alt-ref
        d.submit_play(s,a)
    return eligible,0,0.


def run(start,n,workers):
    low_priority()
    t=time.time()
    with Pool(workers,initializer=low_priority) as pool:
        rows=[]
        for i,row in enumerate(pool.imap(pair,range(start,start+n)),1):
            rows.append(row)
            if i%64==0:
                print(i,round(time.time()-t),flush=True)
    diff=[100*x[2] for x in rows]
    avg=statistics.mean(diff)
    half=1.96*statistics.stdev(diff)/math.sqrt(n)
    print(dict(n=n,eligible=sum(r[0] for r in rows),changed=sum(bool(r[1]) for r in rows),
               nonzero=sum(bool(x) for x in diff),gain=avg,half=half,lower=avg-half,upper=avg+half,
               passed=avg>half,seconds=time.time()-t))
    for i,(k,trick,x) in enumerate(rows):
        if trick:
            print(start+i,k,trick,x)


if __name__=='__main__':
    run(*map(int,sys.argv[1:]))
