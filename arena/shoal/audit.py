"""Count exclusions independently of labels."""
import gzip,json,sys
from collections import Counter
from screen import low_priority,paths,train_range
low_priority()
for train in (True,False):
    counts=Counter()
    for path in paths(sys.argv[1],train):
        with gzip.open(path) as f:
            r=json.load(f)
        if r['rulesId']!='std-1':
            counts['variant']+=1
        elif r['forfeit']:
            counts['forfeit']+=1
        elif not r.get('block'):
            counts['no block']+=1
        elif any(train_range(g['gameId'])!=train for g in r['block']['games']):
            counts['boundary']+=1
        else:
            counts['eligible']+=1
    print('training' if train else 'test',counts)
