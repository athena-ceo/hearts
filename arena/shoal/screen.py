# Copyright (c) 2027 Athena Decision Systems SAS.
import bisect, gzip, json, math, sys, time
from collections import defaultdict
from pathlib import Path
from multiprocessing import Pool
from hearts.arena_record import read
from hearts.players.belief import shared_belief, seen_from, guesses
from hearts.players.inference import from_view
from hearts.cards import INDEX
from hearts.rules import legal_cards

Q = 1 << INDEX["SQ"]


def observations(game):
    scores = [0]*4
    net = shared_belief("BELIEF-5")
    for h in game.hands:
        hands = [(set(d)-set(p)) | set(r) for d,p,r in zip(h.dealt,h.passed,h.received)]
        assert all(len(a)==13 for a in hands)
        broken = False
        for i,t in enumerate(h.tricks[:5]):
            seat = t['leader']
            me = seat-1
            if i and 'SQ' not in hands[me]:
                suits = {c[0] for c in legal_cards(hands[me],[],broken,False)}
                if len(suits)>1 and suits & set('CD'):
                    v = dict(seat=seat, hand=sorted(hands[me]), scores=scores,
                             direction=h.direction, passed=h.passed[me], received=h.received[me],
                             history=h.tricks[:i], trick=dict(leader=seat,cards=[]))
                    deals = guesses(from_view(v), net.chances(*seen_from(v)), 128,
                                    game.id*10000+h.number*10+i)
                    holders = [next(a for a in d if a & Q) for d in deals]
                    actual = next(a for a in hands if 'SQ' in a)
                    for s in sorted(suits & set('CD')):
                        mask = 8191 << (13*'CD'.index(s))
                        k = sum(not (a & mask) for a in holders)
                        cell = (bisect.bisect_right([1,4,10,20,40,70,100,125,128],k),
                                min(2,sum(r['cards'][0][0]==s for r in h.tricks[:i])),
                                'SQ' in v['passed'], any(c[0]==s for c in v['received']))
                        yield cell,k/128,int(all(c[0]!=s for c in actual))
            if 'SQ' in t['cards']:
                break
            for j,c in enumerate(t['cards']):
                hands[(me+j)%4].remove(c)
                broken |= c[0]=='H'
        scores = [a+b for a,b in zip(scores,h.points)]


def train_range(n):
    return 80000<=n<95000


def extract(path):
    with gzip.open(path) as f:
        r=json.load(f)
    if r['rulesId']!='std-1' or r['forfeit'] or not r.get('block'):
        return None
    b=r['block']
    gid=r['gameId']
    if any(train_range(g['gameId'])!=train_range(gid) for g in b['games']):
        return None
    game=read(r)
    if not game.winner or any(len(h.tricks)!=13 for h in game.hands):
        return None
    return b['first'], list(observations(game))


def paths(root,train):
    for p in sorted(Path(root).glob('*/*.json.gz')):
        n=int(p.name.split('.')[0])
        if 20000<=n<=100004 and train_range(n)==train and bool(n%20)==train:
            yield p


def low_priority():
    if sys.platform == 'darwin':
        import ctypes
        # macOS utility QoS, below default and interactive tasks
        if ctypes.CDLL(None).pthread_set_qos_class_self_np(0x11,0):
            raise RuntimeError("Cannot set utility QoS")
    else:
        import os
        os.nice(12)


def run(root,workers):
    low_priority()
    cells=defaultdict(lambda:[0,0.])
    blocks=defaultdict(lambda:[0,0.,0.,0])
    started=time.time()
    with Pool(workers,initializer=low_priority) as pool:
        for train in (True,False):
            files=list(paths(root,train))
            print('train' if train else 'test',len(files),'files',flush=True)
            games=rows=0
            for result in pool.imap(extract,files,8):
                if result is None:
                    continue
                block,data=result
                games+=1
                rows+=len(data)
                for key,p,y in data:
                    cell=cells[key]
                    if train:
                        cell[0]+=1
                        cell[1]+=y-p
                    else:
                        q=min(1,max(0,p+cell[1]/(cell[0]+200))) if 0<p<1 else p
                        a=blocks[block]
                        a[0]+=1
                        a[1]+=(p-y)**2
                        a[2]+=(q-y)**2
                        a[3]+=y
                if games%1000==0:
                    print(games,rows,round(time.time()-started),flush=True)
            print('used',games,rows,flush=True)
    n,x,z,events=map(sum,zip(*blocks.values()))
    m=len(blocks)
    delta=(x-z)/n
    half=1.96*math.sqrt(m/(m-1)*sum((a-b-k*delta)**2 for k,a,b,_ in blocks.values()))/n
    print(dict(blocks=m,events=events,baseline=x/n,shoal=z/n,improvement=delta,
               lower=delta-half,upper=delta+half,relative=1-z/x,
               passed=m>=500 and delta>half and 1-z/x>=.02))


if __name__=='__main__':
    run(sys.argv[1],int(sys.argv[2]))
