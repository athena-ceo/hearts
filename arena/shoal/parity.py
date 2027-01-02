"""Fingerprint predictions and labels on training games only."""
import gzip, json, hashlib, sys
from screen import low_priority, paths, observations, read
low_priority()
digest=hashlib.sha256()
count=0
for p in paths(sys.argv[1],True):
    with gzip.open(p) as f:
        r=json.load(f)
    if r['rulesId']!='std-1' or r['forfeit'] or not r.get('block'):
        continue
    digest.update(repr(list(observations(read(r)))).encode())
    count+=1
    if count==20:
        break
print(count,digest.hexdigest())
