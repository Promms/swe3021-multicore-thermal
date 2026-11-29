"""WaFFLe way-shutdown decisions ([WF] Algorithm 1), without gem5.

Once per interval and for every bank on its own: with the bank's miss ratio of
the interval below POWER_DOWN and fewer than WayLimit ways off, one more way
is shut down; with the ratio above POWER_UP and a way off, one way is turned
on; otherwise nothing changes.

Ours, not the paper's (plan section 5, 8.2): a miss is a fetch from memory,
WayLimit is 8, and a bank without accesses in the interval is left as it is.
"""
POWER_DOWN, POWER_UP, WAY_LIMIT = 0.025, 0.04, 8


def decide(accesses, misses, off, down=POWER_DOWN, up=POWER_UP, limit=WAY_LIMIT):
    """Commands of one interval: {bank: 'off' or 'on'}.
    accesses, misses: per bank over the interval. off: ways off per bank now
    (a way still being emptied counts)."""
    commands = {}
    for bank, (a, m, k) in enumerate(zip(accesses, misses, off)):
        if not a:
            continue
        ratio = m / a
        if ratio < down and k < limit:
            commands[bank] = 'off'
        elif ratio > up and k > 0:
            commands[bank] = 'on'
    return commands
