"""Core sleep intervals (hlt, gem5 PowerState CLK_GATED) in ticks, and causal C6 gating shares.

Input: idle/<app>_<pol>.txt.gz (get_idle.sh). Per record and core the file gives the ticks asleep
(CLK_GATED residency, independent of the core clock, so valid under FG-DVFS / GDVFS), the number of
on<->asleep transitions, and quiesceCycles (full length of every sleep that ENDED in the record).
  ongoing sleep at the end of record k:  C_k = C_(k-1) + asleep_k - quiesce_k   (exact)
so the head of a sleep (its start) is exact; its tail in the wake record is exact for <= 2
transitions and otherwise bounded by the longest piece (ticksClkGated::max_value) (counted as 'ambig').
Sleeps that stay inside one record are < 33.3 us, below every threshold used here.

Rule: asleep for T_th -> start C6 entry (T_entry); power is off from the end of the entry until
T_exit before the wake-up is served (the exit runs at full leakage). A wake-up during the entry
gets no saving but pays the transition. The rule uses only the past (no oracle). 'oracle' mode:
sleeps >= T_th known at their start, off at once (chip_bound res12 in ticks).

python3 sleeps.py <D> : writes <D>/gate/<app>_<pol>/<rule>.json + <D>/sleeps_summary.json
"""
import gzip, json, sys
from collections import defaultdict
from pathlib import Path

US = 1e6            # ticks per us (1 ps)
REC = 33_300_000    # ticks per record
CYC = 333
N = 16
T_ENTRY = 87 * US   # AgileWatts (MICRO'22) 3: C6 entry ~87 us
WORK = 10 * US      # a wake-up that leads to >= 10 us awake (rest of its record + the next) is 'work'; the
                    # others are the guest's 1 ms timer ticks on an idle core (2-4 us), which delay no thread
T_EXIT = 133 * US   # intel_idle / AgileWatts Table 1 C6 transition; saving is lost for this long per wake-up
LAT = {'56': 56, '133': 133, '340': 340}    # wake-up latency cases for the time cost (us)


def load(path):
    recs, cur = [], None
    for line in gzip.open(path, 'rt'):
        f = line.split()
        if f[0] == 'B':
            cur = [defaultdict(float) for _ in range(N)]; recs.append([REC, cur])
        elif f[0] == 'simTicks':
            recs[-1][0] = float(f[1])
        else:
            cur[int(f[0])][f[1]] = float(f[2])
    return recs


def core_sleeps(recs, c):
    """[(start, end, ambiguous)] in ticks from the first record; end None = asleep at the end."""
    n = len(recs)
    I, Q, X, M = [], [], [], []
    for ticks, cur in recs:
        r = cur[c]
        I.append(min(r['pwrStateResidencyTicks::CLK_GATED'], ticks))
        Q.append(r['quiesceCycles'] * CYC); X.append(int(r['numTransitions']))
        M.append(min(r['ticksClkGated::max_value'], ticks))
    # state at the start of each record from the parity of the transitions and a record without any
    st = [None] * (n + 1)
    for k in range(n):
        if X[k] == 0:
            st[k] = st[k + 1] = 1 if I[k] > 0.5 * recs[k][0] else 0
    for k in range(n):
        if st[k] is not None and st[k + 1] is None:
            st[k + 1] = st[k] ^ (X[k] & 1)
    for k in range(n - 1, -1, -1):
        if st[k] is None and st[k + 1] is not None:
            st[k] = st[k + 1] ^ (X[k] & 1)
    bad = sum(1 for k in range(n) if st[k] is None or (st[k] ^ (X[k] & 1)) != st[k + 1])
    out, t0, start, carry, short = [], 0.0, None, 0.0, 0
    if st[0]:
        start = None; carry = None       # began before the window
    for k in range(n):
        ticks = recs[k][0]
        if X[k]:
            pieces = X[k]
            if st[k]:                    # the ongoing sleep ends in this record
                internal = (X[k] - 1 - st[k + 1]) // 2
                head = 0.0
                if st[k + 1]:
                    if carry is None:
                        head = 0.0 if X[k] > 2 else max(I[k] - M[k], 0.0)
                    else:
                        head = min(max(carry + I[k] - Q[k], 0.0), I[k])
                tail = I[k] - head if internal == 0 else min(M[k], I[k] - head)
                s = start if start is not None else t0 - max((Q[k] - I[k] + head) if internal == 0 else 0, 0.0) if carry is None else start
                out.append((s if s is not None else t0, t0 + tail, internal > 0)); short += internal
                if st[k + 1]:
                    start, carry = t0 + ticks - head, head
            elif st[k + 1]:              # falls asleep and stays asleep
                short += (X[k] - 1) // 2
                head = min(max(I[k] - Q[k], 0.0), I[k])
                start, carry = t0 + ticks - head, head
            else:
                short += X[k] // 2
        elif st[k] and carry is not None:
            carry += I[k]
        t0 += ticks
    if st[n]:
        out.append((start if start is not None else -1e15, None, False))
    return out, t0, sum(I), short, bad


def rule(sl, end, T, mode, n):
    """-> gated ticks per record [n], entries [(record)], wakes [(tick)]"""
    g, ent, wk = [0.0] * n, [], []
    for s, e, _ in sl:
        stop = e if e is not None else end
        if mode == 'oracle':
            if stop - s < T: continue
            a, b = max(s, 0.0), stop
            if e is not None: wk.append(e)
        else:
            if stop - s < T: continue
            a = max(s + T + T_ENTRY, 0.0)
            b = stop - (T_EXIT if e is not None else 0)
            if s + T >= 0: ent.append(s + T)
            if e is not None: wk.append(e)
        while a < b:
            k = int(a // REC)
            if k >= n: break
            x = min(b, (k + 1) * REC); g[k] += x - a; a = x
    return g, ent, wk


def is_work(recs, c, t, n):
    k = int(t // REC)
    if k >= n: return True
    on = lambda j: REC - min(recs[j][1][c]['pwrStateResidencyTicks::CLK_GATED'], REC) if j < n else 0
    return min(on(k), REC * (k + 1) - t) + on(k + 1) >= WORK


def main(D):
    summ = {}
    for p in sorted((D / 'idle').glob('*.txt.gz')):
        name = p.name[:-7]
        recs = load(p); n = len(recs) - 1        # the last record is cut at the end marker
        cores = [core_sleeps(recs, c) for c in range(N)]
        end = cores[0][1]; run_us = end / US
        s = {'records': n, 'run_us': run_us, 'idle_share': [c[2] / end for c in cores],
             'parity_errors': sum(c[4] for c in cores),
             'numcycles_idle_share': [1 - sum(min(r[1][c]['numCycles'] * CYC, r[0]) for r in recs) / end for c in range(N)],
             'sleeps_in_record': sum(c[3] for c in cores),
             'sleeps_listed': sum(len(c[0]) for c in cores), 'ambiguous': sum(x[2] for c in cores for x in c[0]), 'rules': {}}
        lens = sorted((e if e is not None else end) - max(st, 0) for c in cores for st, e, _ in c[0])
        s['idle_time_share_by_len_us'] = {f'>={x}': sum(v for v in lens if v >= x * US) / end / N for x in (0, 50, 100, 200, 400, 1000)}
        idle = [[round(min(r[1][c]['pwrStateResidencyTicks::CLK_GATED'] / REC, 1.0), 6) for c in range(N)] for r in recs[:n]]
        out = D / 'gate' / name; out.mkdir(parents=True, exist_ok=True)
        zero = [[0] * N for _ in range(n)]
        json.dump({'rule': 'none', 'idle': idle, 'gate': zero, 'entries': zero, 'wakes': zero}, open(out / 'none.json', 'w'))
        for mode, T in [('causal', 50), ('causal', 100), ('causal', 200), ('causal', 400), ('oracle', 400)]:
            tag = f'{mode}{T}'
            G = [rule(c[0], end, T * US, mode, n) for c in cores]
            ev = [[0] * N for _ in range(n)]; wv = [[0] * N for _ in range(n)]
            for c, (_, ent, wk) in enumerate(G):
                for t in ent:
                    if 0 <= t // REC < n: ev[int(t // REC)][c] += 1
                for t in wk:
                    if 0 <= t // REC < n: wv[int(t // REC)][c] += 1
            json.dump({'rule': tag, 'idle': idle, 'gate': [[round(min(g[0][k] / REC, 1.0), 6) for g in G] for k in range(n)],
                       'entries': ev, 'wakes': wv}, open(out / f'{tag}.json', 'w'))
            w_all = [len(g[2]) for g in G]
            work = [[t for t in g[2] if is_work(recs, c, t, n)] for c, g in enumerate(G)]
            w = [len(x) for x in work]
            # wake-ups of several cores within one record overlap: counted once for the serial bound
            rec_w = len({int(t // REC) for x in work for t in x})
            s['rules'][tag] = {'gated_share': sum(sum(g[0]) for g in G) / (n * REC * N), 'entries': sum(len(g[1]) for g in G),
                               'wakes_total': sum(w_all), 'work_wakes_total': sum(w), 'work_wakes_worst_core': max(w), 'work_wake_records': rec_w,
                               'cost_worst_core_pct': {k: 100 * max(w) * v / run_us for k, v in LAT.items()},
                               'cost_mean_core_pct': {k: 100 * sum(w) / N * v / run_us for k, v in LAT.items()},
                               'cost_serial_pct': {k: 100 * rec_w * v / run_us for k, v in LAT.items()}}
        summ[name] = s
        r = s['rules']
        print(name, 'n', n, 'idle %.3f (numCycles %.3f)' % (sum(s['idle_share']) / N, sum(s['numcycles_idle_share']) / N),
              'parity', s['parity_errors'], 'ambig', s['ambiguous'], '/', s['sleeps_listed'], 'short', s['sleeps_in_record'],
              ' '.join('%s g%.3f w%d c%.2f/%.2f' % (k, v['gated_share'], v['work_wakes_worst_core'], v['cost_worst_core_pct']['133'], v['cost_serial_pct']['133']) for k, v in r.items()), flush=True)
    json.dump(summ, open(D / 'sleeps_summary.json', 'w'), indent=1)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
