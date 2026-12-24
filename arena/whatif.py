# Copyright (c) 2026 Athena Decision Systems SAS.
"""Candidate play rules for Chimera tried on the positions arena/gauge.py recorded, without playing a game: each deal is
replayed with Chimera's own cards, the candidate rules choose at each decision, and the look-ahead's ratings say what
their card gives up (points of chance of finishing first).

    score(text, deals(path))  -> [(row, card, cost)], one for each decision.

It is a filter, not a proof: the ratings suppose that the networks play the rest of the deal, and the cards seen are
those Chimera's own play led to.  What passes here is measured in games.
"""
import json
import os
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

import gauge  # noqa: F401  (puts backend/ on the path)
from hearts.cards import PASS_OFFSET, points
from hearts.players.cardlib import RuleError
from hearts.players.chimera import RULES_CHIMERA_V4, Chimera
from hearts.players.expert.vocabulary import VOCABULARY
from hearts.rules import legal_cards
from rulebook import load_text

HERE = Path(__file__).resolve().parent


def mine_in(trick, seat):
    k = (seat - trick["leader"]) % 4
    return trick["cards"][k] if k < len(trick["cards"]) else None


def dealt(view):
    """The 13 cards I was dealt, from a position."""
    held = set(view["hand"]) | {mine_in(t, view["seat"]) for t in view["history"]}
    return sorted((held - set(view["received"] or [])) | set(view["passed"] or []))


def deals(path):
    """The recorded decisions, a list a deal, in order of play."""
    found = defaultdict(list)
    for line in open(path):
        row = json.loads(line)
        if row["kind"] == "play" and "view" in row:
            found[row["game"], tuple(dealt(row["view"]))].append(row)
    return [sorted(rows, key=lambda r: r["trick_number"]) for rows in found.values()]


def replay(rules, rows):
    """The card these rules choose at each recorded decision of a deal, the deal having gone as it did."""
    last = rows[-1]["view"]
    seat, direction = last["seat"], last["direction"]
    me = Chimera("what if", rules=rules)
    me.search.tricks = (99, 99)  # The rules alone.
    me.give_hand(dealt(last), seat)
    me.pass_out({"direction": direction, "scores": last["scores"], "hand": dealt(last)}, replaying=True)
    if direction:
        for card in list(me.pass_cards):
            me.hand.add(card)
        for card in last["passed"]:
            me.hand.remove(card)
        target = me.get_opponent((seat - 1 + PASS_OFFSET[direction]) % 4 + 1)
        target.hand_cards[:] = list(last["passed"])
        me.pass_cards = list(last["passed"])
        me.pass_in(list(last["received"]))
    tricks = list(last["history"]) + [{**last["trick"], "winner": None}]
    asked, out, broken, taken = {r["trick_number"]: r for r in rows}, [], False, [0, 0, 0, 0]
    for number, trick in enumerate(tricks, 1):
        k = (seat - trick["leader"]) % 4
        before = list(trick["cards"][:k])
        heart_before = broken or any(c[0] == "H" for c in before)
        hand = me.hand.cards()
        legal = legal_cards(hand, before, heart_before, number == 1)
        view = {"seat": seat, "direction": direction, "hand": hand, "scores": last["scores"], "legal": legal,
                "trick": {"leader": trick["leader"], "cards": before}, "hearts_broken": heart_before,
                "first_trick": number == 1, "history": tricks[:number - 1], "passed": last["passed"],
                "received": last["received"], "taken": list(taken), "decision": "play", "phase": "play"}
        card = me.play(view)
        if number in asked:
            out.append(card)
        if trick["winner"] is None:
            break
        actual = trick["cards"][k]
        if actual != card:
            me.hand.add(card)
            me.hand.remove(actual)
        broken = broken or any(c[0] == "H" for c in trick["cards"])
        taken[trick["winner"] - 1] += sum(points(c) for c in trick["cards"])
        me.trick(trick)
    return out


_job = None


def _start(text, found):
    global _job
    _job = compiled(text), found


def _one(i):
    rules, found = _job
    return [(i, k, card) for k, card in enumerate(replay(rules, found[i]))]


def compiled(text):
    """Chimera's rules with these laid over them ("": as they are)."""
    return load_text(text, VOCABULARY, RULES_CHIMERA_V4, failure=RuleError) if text else RULES_CHIMERA_V4


def score(text, found, jobs=None):
    """[(row, card, cost)] for every recorded decision, with the rules of this text laid over Chimera's."""
    compiled(text)  # A text that can't be read fails here, once, not in every worker for ever.
    out = []
    with Pool(jobs or os.cpu_count(), _start, (text, found)) as pool:
        for part in pool.imap_unordered(_one, range(len(found)), 8):
            for i, k, card in part:
                row = found[i][k]
                if card in row["outlook"]:
                    out.append((row, card, 100 * (max(row["outlook"].values()) - row["outlook"][card])))
    return out
