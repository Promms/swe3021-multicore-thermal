"""Hand-solved cases for the WaFFLe way-shutdown rule ([WF] Algorithm 1)."""
import unittest

from problem2.waffle_policy import decide


class WayPolicyTests(unittest.TestCase):
    def test_low_ratio_shuts_one_way_down(self):
        self.assertEqual(decide([1000], [24], [0]), {0: 'off'})        # 0.024 < 0.025

    def test_between_the_thresholds_nothing_changes(self):
        self.assertEqual(decide([1000, 1000, 1000], [25, 30, 40], [3, 3, 3]), {})   # 0.025, 0.03, 0.04

    def test_high_ratio_turns_one_way_on(self):
        self.assertEqual(decide([1000], [41], [3]), {0: 'on'})         # 0.041 > 0.04

    def test_high_ratio_with_every_way_on_does_nothing(self):
        self.assertEqual(decide([1000], [500], [0]), {})

    def test_way_limit_is_not_passed(self):
        self.assertEqual(decide([1000], [0], [8]), {})
        self.assertEqual(decide([1000], [0], [7]), {0: 'off'})
        self.assertEqual(decide([1000], [0], [2], limit=2), {})

    def test_banks_decide_on_their_own(self):
        self.assertEqual(decide([1000, 1000, 1000, 0], [0, 100, 30, 0], [0, 2, 5, 4]),
                         {0: 'off', 1: 'on'})

    def test_a_bank_without_accesses_is_left_alone(self):
        self.assertEqual(decide([0, 0], [0, 0], [0, 4]), {})

    def test_other_thresholds(self):
        self.assertEqual(decide([1000], [60], [3], up=0.08), {})       # [WF] 5.5: POWER_UP 8%
        self.assertEqual(decide([1000], [81], [3], up=0.08), {0: 'on'})


if __name__ == '__main__':
    unittest.main()
