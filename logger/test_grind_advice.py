#!/usr/bin/env python3
"""Tests for the trend-based grind advice. Stdlib only:

    python3 logger/test_grind_advice.py
"""

from __future__ import annotations

import json
import sys
import tempfile
import types
import unittest

# logger.py imports paho, which only the container has.
for name in ("paho", "paho.mqtt", "paho.mqtt.client"):
    sys.modules.setdefault(name, types.ModuleType(name))
sys.modules["paho"].mqtt = sys.modules["paho.mqtt"]
sys.modules["paho.mqtt"].client = sys.modules["paho.mqtt.client"]

import logger  # noqa: E402

BAG = {"bean_brand": "Seven Seeds", "bean_type": "Golden Gate", "roast_date": "2026-11-11"}


def shots(times, grind=150, bag=BAG, dose=20.0, ground=20.02, final=40.0, dwell=None, start=0):
    """Index entries, one per shot time (pump on to pump off), in time order."""
    out = []
    for i, t in enumerate(times, start):
        meta = dict(bag, bean_weight_g=dose, ground_weight_g=ground, grinder_setting=grind)
        entry = {"file": f"f{i:03d}.json", "saved_at": f"2026-11-20T{i // 60:02d}:{i % 60:02d}:00Z",
                 "shot_id": str(1000 + i), "pump_off_at_s": t, "final_weight_g": final,
                 "metadata": meta}
        if dwell is not None:
            entry["dwell_s"] = dwell
        out.append(entry)
    return out


def modes(entries):
    logger._annotate_grind_advice(entries)
    return [(e["grind_advice"]["advice"], e["grind_advice"]["mode"]) for e in entries]


def advice(entries):
    logger._annotate_grind_advice(entries)
    return entries[-1]["grind_advice"]


class GrindAdviceTest(unittest.TestCase):
    def test_too_few_shots_holds(self):
        got = advice(shots([34] * 5))
        self.assertEqual((got["advice"], got["shots"]), ("hold", 5))

    def test_two_mornings_of_slow_shots_say_coarser(self):
        got = advice(shots([33] * 6))
        self.assertEqual((got["advice"], got["step_um"], got["to_um"]), ("coarser", 2, 152))
        self.assertEqual(got["median_error_s"], 3.0)

    def test_fast_shots_say_finer(self):
        got = advice(shots([27] * 6))
        self.assertEqual((got["advice"], got["step_um"], got["to_um"]), ("finer", 2, 148))

    def test_five_seconds_off_takes_the_bigger_step(self):
        got = advice(shots([35.5] * 6))
        self.assertEqual((got["advice"], got["step_um"], got["to_um"]), ("coarser", 4, 154))

    def test_inside_the_band_holds(self):
        self.assertEqual(advice(shots([32.5] * 6))["advice"], "hold")

    def test_shots_split_either_side_hold(self):
        # Median 2.75 s slow, but only 4 of 6 shots are slow.
        self.assertEqual(advice(shots([33, 33, 33, 32.5, 29, 29]))["advice"], "hold")

    def test_only_the_latest_nine_count(self):
        self.assertEqual(advice(shots([26] * 6 + [30] * 9))["advice"], "hold")

    def test_a_grind_change_restarts_the_count_and_skips_its_first_shot(self):
        entries = shots([33] * 6) + shots([33] * 6, grind=152, start=6)
        got = advice(entries)
        self.assertEqual((got["advice"], got["shots"]), ("hold", 5))
        entries += shots([33], grind=152, start=12)
        self.assertEqual(advice(entries)["advice"], "coarser")

    def test_a_missed_dose_is_left_out(self):
        entries = shots([33] * 5) + shots([33], ground=19.4, start=5)
        self.assertEqual(advice(entries)["shots"], 5)

    def test_a_long_yield_is_projected_back_to_the_target(self):
        # 33 s for 44 g is 30 s for 40 g: counted, and on target.
        got = advice(shots([33] * 6, final=44.0))
        self.assertEqual((got["advice"], got["shots"], got["median_error_s"]), ("hold", 6, 0.0))

    def test_each_shot_keeps_the_advice_as_it_stood_then(self):
        entries = shots([33] * 6)
        logger._annotate_grind_advice(entries)
        self.assertEqual([e["grind_advice"]["advice"] for e in entries],
                         ["hold"] * 5 + ["coarser"])

    def test_a_shot_without_a_grind_reading_has_no_advice(self):
        entries = shots([33] * 6)
        del entries[-1]["metadata"]["grinder_setting"]
        logger._annotate_grind_advice(entries)
        self.assertNotIn("grind_advice", entries[-1])


class BigMissAndDialInTest(unittest.TestCase):
    def test_one_shot_eight_seconds_slow_prompts_at_once(self):
        got = advice(shots([30, 30, 30, 38]))
        self.assertEqual((got["advice"], got["step_um"], got["to_um"], got["mode"], got["reason"]),
                         ("coarser", 6, 156, "dial-in", "big miss"))
        self.assertEqual(got["error_s"], 8.0)

    def test_one_shot_eight_seconds_fast_prompts_finer(self):
        got = advice(shots([22]))
        self.assertEqual((got["advice"], got["step_um"], got["to_um"]), ("finer", 6, 144))

    def test_a_big_step_is_capped_at_eight_microns(self):
        self.assertEqual(advice(shots([45]))["step_um"], 8)

    def test_a_choked_shot_stopped_early_is_projected_to_the_target_yield(self):
        # 6 s to first drop, then 24 s for 27 g: about 41.6 s for 40 g.
        got = advice(shots([30], final=27.0, dwell=6.0))
        self.assertEqual((got["advice"], got["reason"], got["error_s"]), ("coarser", "big miss", 11.6))

    def test_dial_in_judges_every_shot_until_two_in_a_row_land_within_2s(self):
        entries = (shots([38]) + shots([34], grind=156, start=1)
                   + shots([31.5, 30.5, 30], grind=158, start=2))
        self.assertEqual(modes(entries), [("coarser", "dial-in"), ("coarser", "dial-in"),
                                          ("hold", "dial-in"), ("hold", "trend"), ("hold", "trend")])
        self.assertEqual(entries[1]["grind_advice"]["step_um"], 2)
        self.assertEqual(entries[-1]["grind_advice"]["shots"], 1)

    def test_a_miss_during_dial_in_restarts_the_in_band_count(self):
        self.assertEqual(modes(shots([38, 30.5, 33, 30.5]))[-1], ("hold", "dial-in"))

    def test_a_new_bag_starts_dialling_in(self):
        new_bag = dict(BAG, roast_date="2026-11-25")
        got = advice(shots([30] * 6) + shots([33], bag=new_bag, start=6))
        self.assertEqual((got["advice"], got["step_um"], got["mode"], got["reason"]),
                         ("coarser", 2, "dial-in", "dial-in"))


class CurrentAdviceTest(unittest.TestCase):
    def setUp(self):
        logger._index.clear()
        self.addCleanup(logger._index.clear)

    def load(self, entries):
        logger._annotate_grind_advice(entries)
        logger._index.update({e["file"]: e for e in entries})

    def test_published_advice_belongs_to_the_newest_shot(self):
        self.load(shots([33] * 6))
        got = logger.current_advice()
        self.assertEqual((got["shot_id"], got["advice"], got["target_s"]), ("1005", "coarser", 30.0))

    def test_newest_shot_without_a_grind_reading_gives_no_advice(self):
        entries = shots([33] * 6)
        del entries[-1]["metadata"]["grinder_setting"]
        self.load(entries)
        self.assertEqual(logger.current_advice()["advice"], "none")


class FakeClient:
    def __init__(self):
        self.published = []

    def publish(self, topic, payload, **kwargs):
        self.published.append((topic, payload, kwargs))

    def subscribe(self, topics):
        pass


class PublishTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        logger.OUT = tmp.name
        logger._index.clear()
        logger.shots_in_flight.clear()
        logger.recent_grinds.clear()

    def advice_published(self, client):
        sent = [(json.loads(p), kw) for t, p, kw in client.published if t == "coffee/grind/advice"]
        self.assertTrue(sent, "no advice published")
        return sent[-1]

    def test_saving_a_shot_publishes_its_advice_for_the_dial(self):
        client = FakeClient()
        end = {"shot_id": "42", "duration_s": 30, "final_weight_g": 40.0,
               "samples": [{"t_ms": 0, "weight_g": 0.0}, {"t_ms": 30_000, "weight_g": 40.0}]}
        logger.on_message(client, None, types.SimpleNamespace(
            topic="coffee/shot/end", payload=json.dumps(end).encode()))
        advice, kwargs = self.advice_published(client)
        self.assertEqual(advice["shot_id"], "42")
        self.assertTrue(kwargs.get("retain"))

    def test_connecting_republishes_the_advice(self):
        client = FakeClient()
        logger.on_connect(client, None, None, 0)
        self.advice_published(client)


if __name__ == "__main__":
    unittest.main()
