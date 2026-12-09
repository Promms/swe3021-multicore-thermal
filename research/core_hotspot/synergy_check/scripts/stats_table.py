"""stats_summary.json -> table_stats.md (item 3)."""
import json, sys
d = json.load(open(sys.argv[1])); out = sys.argv[2]
H, Pp = d['hf'], d['paper']
L = ['# Item 3: squash, full events, rename activity in stall intervals, core temperature vs idle', '',
     'HF = team configuration runs (8 apps, base, records 0..n-2 as the thermal runs; power.txt.gz holds only a stats subset: no '
     'renamedInsts / squashedInsts / full events). paper = cmp_paper16c runs (paper configuration, FU pool 2/1/1/1, 5 apps, base, '
     'full stats.txt.gz). w8 fluid = width_static runs_w8 fluidanimate (team configuration, full stats). One stats dump = one '
     '100k-cycle record per core; numCycles counts only ticking cycles, so idle share = 1 - numCycles / 100k.', '',
     '## Squash ratio', '',
     '| app | HF (decoded - committed ops) / decoded | HF undoneMaps / (committed + undone maps) | paper (renamed - committed ops) / renamed | paper rename.squashedInsts / renamed | paper proxy decoded | paper proxy undone |',
     '| --- | --- | --- | --- | --- | --- | --- |']
rows = []
for a, h in H.items():
    p = Pp.get(a)
    L.append(f"| {a} | {100 * h['squash_decoded_minus_committed']:.1f} | {100 * h['squash_undone_maps']:.1f} | "
             + (f"{100 * p['squash_renamed_minus_committed']:.1f} | {100 * p['rename_squashedInsts_per_renamed']:.2f} | {100 * p['proxy_decoded_minus_committed']:.1f} | {100 * p['proxy_undone_maps']:.1f} |" if p else '| | | |'))
w = d['w8_fluidanimate']
L.append(f"| fluidanimate (w8 team cfg, full stats) | | | {100 * w['squash_renamed_minus_committed']:.1f} | {100 * w['rename_squashedInsts_per_renamed']:.2f} | {100 * w['proxy_decoded_minus_committed']:.1f} | {100 * w['proxy_undone_maps']:.1f} |")
m1 = sum(h['squash_decoded_minus_committed'] for h in H.values()) / len(H); m2 = sum(h['squash_undone_maps'] for h in H.values()) / len(H)
L.append(f'| **mean HF 8** | **{100 * m1:.1f}** | **{100 * m2:.1f}** | | | | |')
L += ['', '(%). rename.squashedInsts counts only instructions squashed while in the rename stage; renamed - committed is the '
      'wrong-path work that passed rename.', '',
      '## Full events per ticking cycle (%), rename status share (%)', '',
      '| run | ROB full | IQ full | LQ full | SQ full | regs full | rename Running | Idle | Blocked | Unblocking | Squashing | idle share of wall cycles |',
      '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
for a, p in list(Pp.items()) + [('fluidanimate w8 team', w)]:
    L.append(f"| {a} | " + ' | '.join(f"{100 * p[k]:.2f}" for k in ['ROBFullEvents_per_active_cycle', 'IQFullEvents_per_active_cycle',
             'LQFullEvents_per_active_cycle', 'SQFullEvents_per_active_cycle', 'fullRegistersEvents_per_active_cycle'])
             + ' | ' + ' | '.join(f"{100 * p['rename_status_' + k]:.1f}" for k in ['Running', 'Idle', 'Blocked', 'Unblocking', 'Squashing'])
             + f" | {100 * p['idle_frac']:.1f} |")
L += ['', '## Rename activity by stall quartile (intervals = 100k-cycle record x core with >= 50 % ticking cycles; quartiles by cycles)', '',
      'all = (ROB + IQ + LQ + SQ full events) / ticking cycles; rob = ROB full only. Q1 = least stalled quarter.', '',
      '| run | key | stall share Q1 / Q4 (%) | renamed per cycle Q1 / Q2 / Q3 / Q4 | RAT reads per cycle Q1 / Q4 | Q4 / Q1 renamed | r(stall, renamed/cycle) |',
      '| --- | --- | --- | --- | --- | --- | --- |']
for a, p in list(Pp.items()) + [('fluidanimate w8 team', w)]:
    for key in ('all', 'rob'):
        q = p[f'quartiles_{key}']
        L.append(f"| {a} | {key} | {100 * q[0]['stall_share_mean']:.2f} / {100 * q[-1]['stall_share_mean']:.2f} | "
                 + ' / '.join(f"{x['renamed_per_cycle']:.2f}" for x in q)
                 + f" | {q[0]['rat_reads_per_cycle']:.2f} / {q[-1]['rat_reads_per_cycle']:.2f} | {q[-1]['renamed_per_cycle'] / q[0]['renamed_per_cycle']:.3f} | {p[f'r_{key}_vs_renamed_per_cycle']:+.2f} |")
L += ['', '## Core peak temperature vs idle share (HF, base, per app: Pearson r over the 16 cores)', '',
      'Core temperature = hottest of the core\'s 7 blocks in the bound_hotspot base run (steady = own steady state, tr = transient '
      'maximum). idle = 1 - numCycles / wall cycles over records 0..n-2 (halted / quiesced time).', '',
      '| app | idle mean % | idle min / max % | r(steady peak, idle) | r same, cores idle < 90 % (n out) | r(tr peak, idle) | r(steady peak, committed ops/cycle) | r(idle, core dyn W) | hottest core | its idle % |',
      '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
for a, h in H.items():
    hc = h['per_core'][h['hottest_core']]
    f = lambda x: 'n/a' if x != x else f'{x:+.2f}'
    L.append(f"| {a} | {100 * max(0, h['idle_frac_mean']):.1f} | {100 * max(0, h['idle_frac_min']):.1f} / {100 * h['idle_frac_max']:.1f} | "
             f"{f(h['r_steady_peak_vs_idle'])} | {f(h['r_steady_peak_vs_idle_excl90'])} ({h['n_cores_idle_ge90']}) | {f(h['r_tr_peak_vs_idle'])} | {f(h['r_steady_peak_vs_ops'])} | {f(h['r_idle_vs_dyn'])} | "
             f"core{h['hottest_core']} | {100 * max(0, hc['idle_frac']):.1f} |")
open(out, 'w').write('\n'.join(L) + '\n')
print('\n'.join(L))
