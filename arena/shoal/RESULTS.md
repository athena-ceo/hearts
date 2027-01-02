# Shoal decision | 2 January 2027

**Stop. Keep Heartthrob v9.** Shoal predicted a dangerous holding more
accurately. Its changes to actual play did not show an advantage.

## 1. Can the queen holder discard on this lead? Passed

The fixed screen used 528,446 available club or diamond leads from 14,237
training games. On 55,355 leads from 1,434 separate games (1,433 rotation
blocks), the queen holder was void 13,637 times. Raw Brier loss was 0.144693.
The calibrated prediction scored 0.138212, a 4.48% reduction against the
required 2%. Paired absolute reduction was 0.006481, with a block-clustered
95% interval of [0.005597, 0.007364]. The endpoints refer to absolute loss.
This measures the prediction before resampling or truncating the rollouts.

Of 2,726 candidate test records, 1,291 lacked rotation metadata and one
crossed a training boundary. Thirteen training records crossed boundaries.
The base network's original training membership remains unverified. On 779
training examples the labels matched independent reconstruction from future
plays. The two source revisions produced identical predictions and labels
on these 20 games.

## 2. Does it win more often? Native diagnostic failed

Against the same three native v9 players on 512 paired fresh hands, there
were 268 eligible decisions before divergence or hand end. The bots first
differed on 50 hands. On 48 the final estimated value differed. No illegal
moves or crashes. Mean paired change was **−0.150 first places per 100
hands**, 95% interval **[−0.603, +0.302]**. The predeclared lower bound had
to exceed zero. This does not establish that Shoal is weaker.

Scores were synthetic. Each hand began with fresh opponents. We used the
source version, not the built reference, and valued unfinished games with
the house model. Selection changed the rollout sample, and opening search
on trick 2 could displace later computation. The diagnostic cannot isolate
those effects. Only the original predictions were tested against real labels.
A future experiment could retain the exact v9 samples and search schedule,
weighting the paired payoff difference between cards by queen exposure.
That would isolate the effect of calibration with less sampling noise.

The official built-v9, cross-opponent, 10,000-hand and runner tests were
not run. The kit, Grove and built reference were absent and Docker access
was denied. No Arena submission, downloads, uploads or checkout edits.
