"""Reproduce the fixed training table without consulting test results."""
from screen import Pool, low_priority, paths, extract, defaultdict, sys
import json

if __name__=='__main__':
    low_priority()
    cells=defaultdict(lambda:[0,0.])
    games=rows=0
    with Pool(3,initializer=low_priority) as pool:
        for result in pool.imap(extract, paths(sys.argv[1],True),8):
            if result is None:
                continue
            games+=1
            for key,p,y in result[1]:
                a=cells[key]
                a[0]+=1
                a[1]+=y-p
                rows+=1
            if games%1000==0:
                print(games,rows,flush=True)
    assert (games,rows)==(14237,528446)
    with open('shoal/table.py','w') as f:
        print('RESIDUAL = {',file=f)
        for key,(n,r) in sorted(cells.items()):
            print(f'    {key}: {r/(n+200)!r},',file=f)
        print('}',file=f)
