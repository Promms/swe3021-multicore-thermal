"""Power model pieces for WaFFLe (plan step 8-1): FG-DVFS factors and gated ways."""
import unittest

from problem2.p2_energy import BANKS, PARTS
from problem2.p2_thermal import FG_EVENT, WAY_LEAK, fg_scale, interval_power

HIGH = (0.0, 0.0, 0.0, 0.0, 0.0)


def table(watts):
    names = [f'core{i}_{u}' for i in range(BANKS) for u in PARTS] + [f'{k}{i}' for i in range(BANKS) for k in ('llc', 'router')] + ['mc']
    return {'kelvin': [300, 400], 'leakage_w': {n: [watts, watts] for n in names}, 'tag_share': 0.1}


class FgScaleTests(unittest.TestCase):
    def test_cores_at_the_high_point_get_no_factor(self):
        self.assertEqual(fg_scale([HIGH] * BANKS), {})

    def test_whole_record_at_the_low_point(self):
        scale = fg_scale([(1.0, 0.0, 1.0, 0.0, 0.0)] + [HIGH] * (BANKS - 1))
        self.assertEqual(list(scale), ['core0'])
        p0, events = scale['core0']
        self.assertAlmostEqual(p0, 0.4 * (0.76 / 1.12) ** 2)     # f V^2
        self.assertAlmostEqual(events, FG_EVENT)

    def test_a_ramp_lies_between_the_two_points(self):
        p0, events = fg_scale([(0.0, 1.0, 0.0, 1.0, 0.0)] + [HIGH] * (BANKS - 1))['core0']
        self.assertTrue(0.4 * (0.76 / 1.12) ** 2 < p0 < 0.4)
        self.assertTrue(FG_EVENT < events < 1)


class IntervalPowerTests(unittest.TestCase):
    def setUp(self):
        self.t = table(1.0)
        self.dynamic = dict.fromkeys(list(self.t['leakage_w']) + ['noc'], 0.0)
        self.temps = dict.fromkeys(self.t['leakage_w'], 340.0)
        self.args = (self.dynamic, [1] * BANKS, [True] * BANKS, self.t, self.temps)

    def test_no_waffle_input_changes_nothing(self):
        self.assertEqual(interval_power(*self.args), interval_power(*self.args, fg=None, ways_off=[0] * BANKS))

    def test_gated_ways_cut_the_bank_leakage(self):
        power = interval_power(*self.args, ways_off=[8] + [0] * (BANKS - 1))
        self.assertAlmostEqual(power['llc0'], 1 - 8 * WAY_LEAK)
        self.assertAlmostEqual(power['llc1'], 1.0)

    def test_core_leakage_follows_the_time_shares(self):
        shares = [(0.5, 0.2, 0.0, 0.0, 0.0)] + [HIGH] * (BANKS - 1)
        power = interval_power(*self.args, fg=(table(0.3), shares))
        self.assertAlmostEqual(power['core0_exu'], 0.3 * 1.0 + 0.5 * 0.3 + 0.2 * 0.65)
        self.assertAlmostEqual(power['core1_exu'], 1.0)


if __name__ == '__main__':
    unittest.main()
