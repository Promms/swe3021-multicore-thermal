"""Hand-solved cases for the GDP P1/P2 decision module on a 4x4 mesh (bank = row*4 + col)."""
import unittest

from problem2.gdp_policy import Action, Mesh, P1Policy, P2Policy

OK, BAD = 1.0, 0.9   # IPC 1.0 is the reference; 0.9 is a 10% degradation (>= delta 5%)


def counts(**hot):
    acc = [100] * 16
    for name, value in hot.items():
        acc[int(name[1:])] = value
    return acc


def started(policy):
    assert policy.step(counts(), OK) is None   # T_normal interval
    return policy


class MeshTests(unittest.TestCase):
    def test_xy_hops(self):
        mesh = Mesh()
        self.assertEqual(mesh.hops(5, 7), 2)
        self.assertEqual(mesh.hops(0, 15), 6)
        self.assertEqual(mesh.hops(3, 12), 6)


class P1Tests(unittest.TestCase):
    def three_off(self):
        p = started(P1Policy(Mesh()))
        self.assertEqual(p.step(counts(b0=1000, b1=0), OK), Action('off', 0, 1))
        self.assertEqual(p.step(counts(b5=1000, b6=0), OK), Action('off', 5, 6))
        self.assertEqual(p.step(counts(b2=1000, b6=0), OK), Action('off', 2, 6))
        return p

    def test_no_reconfiguration_during_normal_interval(self):
        p = P1Policy(Mesh(), normal_intervals=2)
        self.assertIsNone(p.step(counts(b5=1000), 1.0))
        self.assertIsNone(p.step(counts(b5=1000), 0.5))
        self.assertAlmostEqual(p.reference_ipc, 0.75)
        self.assertEqual(p.step(counts(b5=1000, b6=0), 0.75), Action('off', 5, 6))

    def test_target_is_coldest_bank_within_distance(self):
        # Bank 15 is colder but 4 hops away; bank 7 is the coldest within 2 hops.
        p = started(P1Policy(Mesh()))
        self.assertEqual(p.step(counts(b5=1000, b15=1, b7=10), OK), Action('off', 5, 7))

    def test_hottest_target_restores_its_oldest_source(self):
        # Bank 0 is older overall but belongs to target 1, not 6.
        p = self.three_off()
        self.assertEqual(p.step(counts(b6=2000), OK), Action('on', 5, 6))
        self.assertEqual(p.off, {0: 1, 2: 6})

    def test_ipc_degradation_restores_oldest_bank(self):
        p = self.three_off()
        self.assertEqual(p.step(counts(b15=2000), BAD), Action('on', 0, 1))

    def test_turned_off_bank_is_never_hottest(self):
        p = self.three_off()
        self.assertEqual(p.step(counts(b0=9000, b9=1000, b13=0), OK), Action('off', 9, 13))

    def test_limit_m(self):
        p = started(P1Policy(Mesh(), m=1))
        self.assertEqual(p.step(counts(b5=1000, b6=0), OK), Action('off', 5, 6))
        self.assertIsNone(p.step(counts(b10=1000), OK))

    def test_nothing_to_restore(self):
        p = started(P1Policy(Mesh()))
        self.assertIsNone(p.step(counts(b5=1000), BAD))


class P2Tests(unittest.TestCase):
    def test_victim_and_nearest_average_target(self):
        # Mean 206.25, std ~301. Banks 1 and 4 (1 hop) are far above average,
        # so the target is the nearest average bank at 2 hops: 2, 5 or 8 -> lowest id.
        p = started(P2Policy(Mesh()))
        self.assertEqual(p.step(counts(b0=0, b1=1000, b4=1000), OK), Action('off', 0, 2))

    def test_degradation_restores_most_recent_bank(self):
        p = started(P2Policy(Mesh()))
        self.assertEqual(p.step(counts(b0=0, b1=1000, b4=1000), OK), Action('off', 0, 2))
        self.assertEqual(p.step(counts(b3=0), OK), Action('off', 3, 2))
        self.assertEqual(p.step(counts(), BAD), Action('on', 3, 2))
        self.assertEqual(p.step(counts(), BAD), Action('on', 0, 2))
        self.assertIsNone(p.step(counts(), BAD))

    def test_target_is_never_victim(self):
        p = started(P2Policy(Mesh()))
        p.step(counts(b0=0, b1=1000, b4=1000), OK)
        action = p.step(counts(b2=0), OK)
        self.assertEqual(action.kind, 'off')
        self.assertEqual(action.bank, 1)

    def test_limit_m_turns_most_recent_bank_on(self):
        # Algorithm 2 line 15: with j == m the else branch turns a bank on.
        p = started(P2Policy(Mesh(), m=1))
        p.step(counts(b0=0), OK)
        action = p.step(counts(b3=0), OK)
        self.assertEqual((action.kind, action.bank), ('on', 0))
        self.assertEqual(len(p.off), 0)


class InputTests(unittest.TestCase):
    def test_wrong_bank_count(self):
        with self.assertRaises(ValueError):
            P1Policy(Mesh()).step([1] * 15, OK)

    def test_nonpositive_reference(self):
        with self.assertRaises(ValueError):
            P2Policy(Mesh()).step(counts(), 0.0)


if __name__ == '__main__':
    unittest.main()
