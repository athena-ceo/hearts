# Reproduce the screen

Source snapshot 9fa1d17. Run from the root of a private extraction of that
revision with the three shoal files DESIGN.md, screen.py and this note.
No third-party packages, Docker or downloads needed on this Mac.

```sh
export PYTHONPATH=backend:.
export PYTHONDONTWRITEBYTECODE=1
clang -O3 -bundle -undefined dynamic_lookup $(python3-config --includes) arena/hnet.c -o _hnet.so
python3 -u shoal/screen.py /Users/harley/Development/hearts/arena/data/games 3
```

The reader verifies the order of play, trick winners and scores. The screen
requires a block identifier and a complete game. Only the leader's own hand,
pass, totals and previous tricks enter predictions. The label is taken from
the post-pass hands after removing all previous tricks. The current lead
and subsequent plays are never inference features. The sample seed uses
game, hand and trick numbers for offline reproducibility.

The raw confidence interval is the mean paired loss difference plus or minus
1.96 times a cluster sandwich standard error. Each block contributes its
sum of paired differences minus the global mean times its number of rows.
Square and sum those contributions, multiply by blocks/(blocks−1), take the
square root and divide by the total row count. The interval conditions on
the fitted table. It does not account for training variation or strategic
changes across versions.

The shared belief weights are fixed. The game-ID split follows selfplay/belief.py.
The original network training manifest is unavailable. In particular, related
rotations could have been seen by the base network even though the new table
has no overlap. Neither baseline nor challenger uses v9's executable.

SHA-256

- DESIGN.md 3afb3f7c2647d3727aa9fb2f660e2354b456f356f9c21c1bbec755efc2d219e4
- BELIEF-5 d5ac5bed3abf93f360bdb18a09ce3acae27d722e2716570c63dee76e5fd1f6d4

## Native diagnostic

The shoal directory also contains the full native intervention, diagnostic,
training table and checks. No change to a checkout is needed. To reconstruct
the two source trees in an empty scratch directory containing shoal/ use

```sh
repo=/Users/harley/Development/hearts
git -C "$repo" archive 9fa1d17 backend arena/hnet.c | tar -xf -
mkdir -p refreshed
git -C "$repo" archive bb1dbee backend arena/hnet.c | tar -xf - -C refreshed
for tree in . refreshed; do
  clang -O3 -bundle -undefined dynamic_lookup $(python3-config --includes) "$tree/arena/hnet.c" -o "$tree/_hnet.so"
done
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=backend:.
python3 shoal/check.py "$repo/arena/data/games"
python3 shoal/audit.py "$repo/arena/data/games"
# Optional, regenerates table.py from this specific corpus
python3 shoal/fit.py "$repo/arena/data/games"
export PYTHONPATH=refreshed/backend:refreshed:.
python3 -P -m shoal.verify
python3 -P -u -m shoal.duel 270102000 512 3
# Native player on standard input and output
python3 -P -m shoal
```

Use Python 3.12. The -P matters so the earlier native extension in the
current directory cannot shadow the refreshed one. The native prototype
uses Python for cell fitting and sampling. The initial cost projection
assumed a C implementation. The 32-call reserve is provisional. Opening
trick 2 can spend part of the existing search budget earlier in the hand.
No WASM fuel or memory claim follows from the native test.
