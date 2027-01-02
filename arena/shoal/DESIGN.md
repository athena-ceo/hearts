# Shoal | 2 January 2027 | before looking at outcomes

**Bet.** A queen dump requires two facts in the *same* hand. A sampler can get
each card's owner roughly right and still misprice whether the queen holder
is void in clubs or diamonds. Passing three cards together and deliberately
shortening a suit induce correlations. Test this joint event directly. It
has an observable label even for the suit the leader didn't choose. No
counterfactual trick winner or Wren imitation is needed.

**Decision.** Keep the house pass, candidate policy and first-place evaluator.
On leads in tricks 2–5 with the queen outstanding elsewhere, generate 128
feasible deals using BELIEF-5 and the house sampler. For each available
club/diamond lead tag each deal by whether the queen holder lacks that suit.
Estimate the true event frequency by the calibration below. Partition deals
by the two tags. Adjust the four cell masses by three rounds of alternating
proportional fitting to those frequencies, leaving empty cells empty. Cap
mass ratios at 3 and renormalize. Systematically resample the existing
rollout budget across these cells, using identical worlds for all candidates.
Score every card by game win probability, including moons and tied endings.
A void permits the dump, it doesn't mandate it. Let the simulated player
decide. Keep the original search elsewhere. No player names or hidden
information at runtime.

**Learning.** For each suit pool across suits, bin the number of positive
samples (0, 1–3, 4–9, 10–19, 20–39, 40–69, 70–99, 100–124, 125–127, 128).
Within bin split by number of completed rounds of suit (0, 1, 2+),
whether we passed the queen and whether we received any of this suit.
Predict sample fraction plus mean training residual in cell, shrunk by
200 zero-residual examples, clipped to [0,1]. Preserve unanimous samples.
No tuning. This deliberately small correction must earn its place.

**Cost estimate, not measured fuel.** Reuse the belief call. 128 × at most
39 card assignments × an estimated 1,500 WASM instructions including
feasibility checks, plus 2M for tags, fitting and resampling in C, about
9.5M per eligible lead, under 38M per hand at four leads. Reserve 12M per
lead from search, never add rollouts. Table under 2 KiB. Using the brief's
58% as a planning baseline gives about 5.84B per hand before offsets.
Check both limits and memory on the official runner before deployment.

**Gate 1, cheapest falsifier.** Local completed standard games. Train on
IDs 80000–94999 excluding multiples of 20. Test only IDs divisible by 20
(the house belief training script's holdout rule), 20000–79999 or
95000–100004. Exclude entire rotation blocks crossing training boundaries.
Use all eligible actual leads with two or more legal suits, one observation
per available minor suit. Baseline is the same 128 raw samples. Require
at least 2% relative reduction in mean squared probability error (Brier),
lower 95% bound on paired improvement above zero clustered by rotation
block, and at least 500 test blocks. Otherwise stop. This screens the
calibrator, not all possible joint models.

**If it passes**, on fresh simulated deals require a positive lower 95%
bound on paired first-place gain against built v9 before packaging. Freeze
before the owner's independent 10,000+ hand test (+0.5/100, lower bound
above +0.2), positive transfer to Wren 6/Ava 5 and clean runner games.
