"""GDP LLC bank shutdown policies: P1 (Algorithm 1) and P2 (Algorithm 2).

This module only decides. Migration, remapping and bank state live in gem5
(plan steps 3 and 4). The gem5 loop calls ``step`` once per interval T with the
per-bank LLC access counts and the system IPC of that interval, and carries out
the returned action. Choices the paper leaves open are marked "our decision";
plan step 5 lists them.
"""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Action:
    kind: str    # 'off': migrate bank to target, then turn it off. 'on': turn bank on, migrate back from target.
    bank: int
    target: int


class Mesh:
    """Bank i sits at tile i of a row-major mesh; distance is XY hop count."""

    def __init__(self, cols=4, rows=4):
        self.cols, self.banks = cols, cols * rows

    def hops(self, a, b):
        return abs(a % self.cols - b % self.cols) + abs(a // self.cols - b // self.cols)


class BankPolicy:
    def __init__(self, mesh, m, delta, normal_intervals=1):
        self.mesh, self.m, self.delta = mesh, m, delta
        self.normal_intervals = normal_intervals
        self.off = {}        # turned-off bank -> its target
        self.order = []      # turned-off banks, oldest first
        self.reference_ipc = None
        self._normal_ipc = []

    @property
    def targets(self):
        return set(self.off.values())

    def step(self, accesses, ipc):
        """Decide after one interval. Returns an Action or None."""
        if len(accesses) != self.mesh.banks:
            raise ValueError(f'expected {self.mesh.banks} bank counts, got {len(accesses)}')
        if self.reference_ipc is None:
            # T_normal: no reconfiguration; its average IPC is the "original average IPC".
            self._normal_ipc.append(ipc)
            if len(self._normal_ipc) == self.normal_intervals:
                self.reference_ipc = sum(self._normal_ipc) / len(self._normal_ipc)
                if self.reference_ipc <= 0:
                    raise ValueError('reference IPC must be positive')
            return None
        degradation = (self.reference_ipc - ipc) / self.reference_ipc
        on = [b for b in range(self.mesh.banks) if b not in self.off]
        action = self._decide(accesses, degradation, on)
        if action and action.kind == 'off':
            self.off[action.bank] = action.target
            self.order.append(action.bank)
        elif action:
            del self.off[action.bank]
            self.order.remove(action.bank)
        return action

    def _turn_on(self, bank):
        return Action('on', bank, self.off[bank])


class P1Policy(BankPolicy):
    """Algorithm 1: turn off the hottest bank onto the coldest bank within D hops."""

    def __init__(self, mesh, m=10, delta=0.05, distance=2, normal_intervals=1):
        super().__init__(mesh, m, delta, normal_intervals)
        self.distance = distance

    def _decide(self, accesses, degradation, on):
        # Hotness = interval access count (S8). Ties go to the lower bank id.
        hottest = min(on, key=lambda b: (-accesses[b], b))
        targets = self.targets
        if hottest not in targets and degradation < self.delta and len(self.off) < self.m:
            near = [b for b in on if b != hottest and self.mesh.hops(hottest, b) <= self.distance]
            if not near:
                return None
            target = min(near, key=lambda b: (accesses[b], self.mesh.hops(hottest, b), b))
            return Action('off', hottest, target)
        if (hottest in targets or degradation >= self.delta) and self.off:
            if hottest in targets:
                # Line 17: least recently turned-off source of this target.
                bank = next(b for b in self.order if self.off[b] == hottest)
            else:
                # Our decision: an IPC restore with a non-target hottest bank
                # turns on the least recently turned-off bank overall.
                bank = self.order[0]
            return self._turn_on(bank)
        return None


class P2Policy(BankPolicy):
    """Algorithm 2: turn off the least used bank onto a near, average-usage bank."""

    def __init__(self, mesh, m=12, delta=0.05, normal_intervals=1):
        super().__init__(mesh, m, delta, normal_intervals)

    def _decide(self, accesses, degradation, on):
        # Algorithm 2 lines 11-16: shut a bank down only if the degradation is
        # below delta and j < m; otherwise turn on the most recently turned-off
        # bank. So with j == m a bank is turned on even without degradation.
        if degradation >= self.delta or len(self.off) >= self.m:
            return self._turn_on(self.order[-1]) if self.off else None
        targets = self.targets
        victims = [b for b in on if b not in targets]   # a target is never turned off (S2)
        if not victims:
            return None
        victim = min(victims, key=lambda b: (accesses[b], b))
        others = [b for b in on if b != victim]
        if not others:
            return None
        # Our decision: "average usage" = within one standard deviation of the
        # mean over powered-on banks. The nearest such bank is the target.
        mean = sum(accesses[b] for b in on) / len(on)
        std = math.sqrt(sum((accesses[b] - mean) ** 2 for b in on) / len(on))
        band = [b for b in others if abs(accesses[b] - mean) <= std]
        if band:
            key = lambda b: (self.mesh.hops(victim, b), abs(accesses[b] - mean), b)
            target = min(band, key=key)
        else:
            target = min(others, key=lambda b: (abs(accesses[b] - mean), self.mesh.hops(victim, b), b))
        return Action('off', victim, target)
