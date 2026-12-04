<!-- Draft for Harley to send, in reply to Philippe's email of 2026-11-29 (in French; this reply in English).
     Not sent. Figures from the arena's leaderboard on the evening of 2026-11-29. -->

**Subject:** Re: Your HEARTS revival, and an arena its players could enter

Hi Philippe,

Thanks for the invitation and for the clear answers. Good to know that entered bots stay their authors' property,
and that the arena's game records may be used for training.

Our three players are entered: **Expert1986** (the 1986 rule-based expert system), **HeartsNet** (the neural network
trained by self-play) and **Conservative1986** (the 1986 rule-of-thumb player). Each runs our own Python code, so what
plays in your arena is exactly what plays on our site, and none has forfeited a game.

HeartsNet is doing well: second on the leaderboard after its first 2,200 games, behind Ava. The two 1986 players find
your field much harder, near the bottom of the regular bots; the arena's games already show us where the Expert loses,
which is exactly the kind of data we hoped for.

Two small things I ran into:

- Requests to the API from Python's standard library (urllib) are refused with a 403, while the same requests from
  curl or a browser go through. It seems to be the default User-Agent; setting our own fixed it.
- The API documents entering a bot but not setting its description, which I had to do on the My bots page.

The guide and the local runner made the whole thing easy. I'll look out for the Discord server.

Best,
Harley
