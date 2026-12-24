#!/usr/bin/env python3
# Copyright (c) 2026 Athena Decision Systems SAS.
"""Hold the games in C (selfplay/fastplay.c) to the Python the players use: every deal replayed through hearts.game, every
recorded decision against network_features.encode and the network's own shares, the pay against the scores.

    selfplay/.venv/bin/python selfplay/test_fastplay.py
"""
import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import fastplay  # noqa: E402
from netfile import read_weights  # noqa: E402

from hearts.cards import DECK, INDEX  # noqa: E402
from hearts.game import RULES, Deal, Game  # noqa: E402
from hearts.players import network_features as features  # noqa: E402
from hearts.players.network import Weights, weights_file  # noqa: E402

DIRECTIONS = ["Left", "Across", "Right", None]


def cards(mask):
    return [c for i, c in enumerate(DECK) if mask >> i & 1]


class AgainstTheGame(unittest.TestCase):
    def replay(self, rules, reads):
        layers = read_weights(weights_file("HEARTSNET-2"))
        weights = Weights(name="HEARTSNET-2")
        rng = np.random.default_rng(3)
        value = [(rng.normal(0, 0.05, (h, w)).astype(np.float32), np.zeros(h, np.float32))
                 for h, w in ((256, features.DEDUCED), (256, 256), (1, 256))]
        net = fastplay.load(layers)
        first, final, (obs, actions, logps, advantages, returns), deals = fastplay.play(
            [(net, reads)], [[0] * 4] * 2, learn=[15, 15], value=fastplay.load(value), seed=11,
            totals=[[0] * 4, [50, 55, 60, 45]], numbers=[1, 3], rules=rules, bonus=2.0, log=True)
        variant = RULES[rules].get("variant")
        jack = variant["jack"] if variant and reads else 0
        at, by_game, totals, seats, paid = 0, [], None, None, None
        for hands, direction, start, moves, scores in deals:
            if totals is None or totals != list(start):
                by_game.append([[], [], [], []])
            totals = list(start)
            deal = Deal([cards(h) for h in hands], DIRECTIONS[direction], 1, totals, RULES[rules]["moon"], variant)
            moves = [DECK[c] for c in moves]
            if DIRECTIONS[direction]:
                for s in range(1, 5):
                    three = moves[3 * s - 3:3 * s]
                    for k in range(3):
                        by_game[-1][s - 1].append((deal.view(s), three[:k], three[k]))
                    deal_pass = three
                    deal.submit_pass(s, deal_pass)
                moves = moves[12:]
            for card in moves:
                s = deal.to_play
                view = deal.view(s)
                if len(view["legal"]) > 1:
                    by_game[-1][s - 1].append((view, (), card))
                deal.submit_play(s, card)
            self.assertEqual(deal.phase, "done")
            self.assertEqual(list(scores), deal.scores)
            totals = [a + b for a, b in zip(totals, deal.scores)]
            if max(totals) >= 100 and totals.count(min(totals)) == 1:
                game = len(by_game) - 1
                self.assertEqual(totals, list(final[game]))
                self.assertEqual(totals.index(min(totals)), first[game])
                totals = None
        self.assertEqual(len(by_game), 2)
        for game, by_seat in enumerate(by_game):
            for seat, seen in enumerate(by_seat):
                margin = 0.0
                for k, (view, selected, card) in enumerate(seen):
                    x, legal = features.encode(view, selected, inputs=features.DEDUCED, jack=jack)
                    row = np.zeros(features.DEDUCED, np.int16)
                    for i, v in x.items():
                        row[i] = v
                    self.assertTrue((row == obs[at + k]).all(), (view, np.nonzero(row != obs[at + k])))
                    self.assertEqual(actions[at + k], INDEX[card])
                    scores = weights.scores(x, legal)
                    top = max(scores)
                    total = sum(math.exp(v - top) for v in scores)
                    share = math.exp(scores[legal.index(INDEX[card])] - top) / total
                    self.assertAlmostEqual(math.exp(logps[at + k]), share, places=3)
                # The first decision's return, whatever the value network says: all of the game's pay, but for the bias of
                # the estimate, which is nothing when the values are taken out again.
                values = returns[at:at + len(seen)] - advantages[at:at + len(seen)]
                running, delta = 0.0, []
                for k in range(len(seen)):
                    after = advantages[at + k + 1] if k + 1 < len(seen) else 0.0
                    delta.append(advantages[at + k] - 0.95 * after - (values[k + 1] if k + 1 < len(seen) else 0) + values[k])
                running = sum(delta)
                start = [0] * 4 if game == 0 else [50, 55, 60, 45]
                gained = [int(f) - s for f, s in zip(final[game], start)]
                margin = gained[seat] - (sum(gained) - gained[seat]) / 3
                self.assertAlmostEqual(running, -margin / 26 + (2.0 if first[game] == seat else 0.0), places=2)
                at += len(seen)
        self.assertEqual(at, len(actions))
        return sum(len(s) for g in by_game for s in g)

    def test_every_rule_set(self):
        for rules in ("std-1", "moon-26", "omnibus"):
            for reads in (False, True):
                with self.subTest(rules=rules, reads=reads):
                    self.assertGreater(self.replay(rules, reads), 500)

    def test_a_network_wins_a_quarter_of_its_own_games(self):
        net = fastplay.load(read_weights(weights_file("HEARTSNET-2")))
        first, final, _, _ = fastplay.play([(net, False)], np.zeros((2000, 4)), seed=5)
        self.assertTrue((np.abs(np.bincount(first, minlength=4) / 2000 - 0.25) < 0.05).all())
        self.assertTrue((final.max(1) >= 100).all())
        self.assertGreater(Game(seed=1, rules="std-1").over_score, 0)


if __name__ == "__main__":
    unittest.main()
