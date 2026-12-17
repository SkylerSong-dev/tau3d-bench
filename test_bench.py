import json
import tempfile
import unittest
from pathlib import Path

from bench import episode, oracle, reliability
from cases import FAMILIES, scenario
from geometry import build, matches


class TestBench(unittest.TestCase):
    def play(self, case, actions, upfront=False):
        with tempfile.TemporaryDirectory() as tmp:
            return episode(case, upfront, actions, Path(tmp) / "run")

    def test_reference(self):
        for family in FAMILIES:
            for seed in range(5):
                c = scenario(family, seed)
                for mode in (False, True):
                    self.assertTrue(self.play(c, oracle(c, mode), mode)["success"])

    def test_ignored_revision(self):
        c = scenario("tray", 0)
        result = self.play(c, oracle(dict(c, final=c["first"]), False))
        self.assertFalse(result["checks"]["shape"])

    def test_skip_review(self):
        c = scenario("plate", 0)
        self.assertFalse(self.play(c, oracle(c, True))["success"])

    def test_guess_blocked(self):
        c = scenario("blocked", 0)
        self.assertFalse(self.play(c, oracle(c, True))["success"])

    def test_missing_hole(self):
        ops = scenario("plate", 1)["final"]
        self.assertFalse(matches(build(ops[:-1]), ops))
        self.assertTrue(matches(build([ops[0], ops[2], ops[1]]), ops))

    def test_invalid(self):
        c = scenario("spacer", 0)
        for raw in ["no", json.dumps({"action": "submit", "ops": []})]:
            self.assertFalse(self.play(c, lambda _, raw=raw: (raw, {}))["success"])

    def test_reliability(self):
        self.assertEqual(reliability([3, 2, 1], 3, 2), 4 / 9)
