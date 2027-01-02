# Secondary screen fixed before play

The formal test requires built v9, unavailable here. Run a separate native
diagnostic against the source at bb1dbee. A successful diagnostic needs a
positive lower 95% bound on the mean paired gain in first-place probability
and zero illegal moves. No settings selected from it. It cannot certify the
formal gate. Stop on failure.

512 independent shuffled hands, seeds 270102000 through 270102511. Cycle
pass directions by sampling a random number of prior hands from 0 to 8.
Generate plausible scores by giving a random seat the queen and distributing
13 hearts independently each prior hand. Score moons normally. Retry if the
game already ended. This intentionally artificial score distribution is a
limitation. Random focal seat, three native v9 opponents, no identities or
history across hands. Evaluate both results using the same house first-place
model, exact at a unique terminal win. Report 1.96 paired standard errors.
Compare complete hands including unchanged ones. Shared prefixes may be
reused when the player state is identical. No filtering by agreement.

Implementation checks before the diagnostic require legal moves, repeatable
sampling, unchanged behavior outside the intervention before divergence,
and normalized, nonnegative cell masses with no invented support. Check on
separate seeds. The table is refitted from the original training split only
because the screening run kept its coefficients in memory.
