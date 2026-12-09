"""Item 2: exu (and ren) dynamic power split.
(a) McPAT print_level 5 (team mcpat_p2, 10 records per app, 16 cores summed): exu sub-units.
(b) Team energy model (what bound.py uses), all records 0..n-2: exu / ren by event group.
usage: exu_table.py <p2check/synergy_check dir> <out.json> <out.md>
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcpat_parse import parse

D = Path(sys.argv[1]); out_json, out_md = sys.argv[2], sys.argv[3]
APPS = ['blackscholes', 'bodytrack', 'canneal', 'dedup', 'fluidanimate', 'freqmine', 'streamcluster', 'swaptions']
MC = [('Instruction Window', 'int IQ'), ('FP Instruction Window', 'fp IQ'), ('ROB', 'ROB'),
      ('Integer RF', 'int RF'), ('Floating Point RF', 'fp RF'), ('Integer ALUs (Count: 4 )', 'int ALU'),
      ('Floating Point Units (FPUs) (Count: 2 )', 'FPU'), ('Complex ALUs (Mul/Div) (Count: 1 )', 'complex ALU'),
      ('Results Broadcast Bus', 'result bus')]
MODEL = [('int IQ wakeup', ['core*/inst_window_wakeup_accesses']), ('int IQ read (issue)', ['core*/inst_window_reads']),
         ('int IQ write (dispatch)', ['core*/inst_window_writes']), ('fp IQ wakeup', ['core*/fp_inst_window_wakeup_accesses']),
         ('fp IQ read (issue)', ['core*/fp_inst_window_reads']), ('fp IQ write (dispatch)', ['core*/fp_inst_window_writes']),
         ('ROB', ['core*/ROB_reads', 'core*/ROB_writes']),
         ('int RF read', ['core*/int_regfile_reads']), ('int RF write', ['core*/int_regfile_writes']),
         ('fp RF read', ['core*/float_regfile_reads']), ('fp RF write', ['core*/float_regfile_writes']),
         ('int ALU', ['core*/ialu_accesses']), ('FPU', ['core*/fpu_accesses']), ('complex ALU', ['core*/mul_accesses']),
         ('result bus', ['core*/cdb_alu_accesses', 'core*/cdb_fpu_accesses', 'core*/cdb_mul_accesses']),
         ('pipeline regs (1/5 share)', ['core*/pipeline_duty_cycle'])]
REN = [('RAT read incl. DCL (int)', ['core*/rename_reads']), ('RAT read incl. DCL (fp)', ['core*/fp_rename_reads']),
       ('RAT write / free list', ['core*/rename_writes', 'core*/fp_rename_writes']), ('pipeline regs (1/5 share)', ['core*/pipeline_duty_cycle'])]
res = {'mcpat': {}, 'model': {}, 'model_ren': {}}
for a in APPS:
    acc, n = {}, 0
    for f in sorted((D / 'exu' / a).glob('dump*/out.txt')):
        p = parse(f.read_text()); n += 1
        acc['exu'] = acc.get('exu', 0) + p['Execution Unit']['Runtime Dynamic']
        acc['Instruction Scheduler'] = acc.get('Instruction Scheduler', 0) + p['Instruction Scheduler']['Runtime Dynamic']
        acc['Register Files'] = acc.get('Register Files', 0) + p['Register Files']['Runtime Dynamic']
        for k, _ in MC:
            acc[k] = acc.get(k, 0) + p[k]['Runtime Dynamic']
    tot = acc['exu']
    res['mcpat'][a] = {'records': n, 'exu_W_per_core': tot / n / 16,
                       'share': {lab: acc[k] / tot for k, lab in MC},
                       'scheduler_share': acc['Instruction Scheduler'] / tot, 'rf_share': acc['Register Files'] / tot,
                       'sum_of_parts_vs_exu': sum(acc[k] for k, _ in MC) / tot}
    s = json.load(open(D / 'split' / f'{a}.json'))
    g, t = s['groups_j'], s['time_s']
    exu = sum(g['exu'].values()) + s['p0_j']['exu']
    res['model'][a] = {'exu_W_per_core': exu / t / 16,
                       'share': {lab: sum(g['exu'].get(k, 0) for k in ks) / exu for lab, ks in MODEL}}
    res['model'][a]['share']['constant P0'] = s['p0_j']['exu'] / exu
    ren = sum(g['ren'].values()) + s['p0_j']['ren']
    res['model_ren'][a] = {'ren_W_per_core': ren / t / 16,
                           'share': {lab: sum(g['ren'].get(k, 0) for k in ks) / ren for lab, ks in REN}}


def mean(d, key):
    return sum(d[a]['share'][key] for a in APPS) / len(APPS)


labs_mc = [lab for _, lab in MC]; labs_m = [lab for lab, _ in MODEL] + ['constant P0']
res['mcpat_mean'] = {lab: mean(res['mcpat'], lab) for lab in labs_mc}
res['model_mean'] = {lab: mean(res['model'], lab) for lab in labs_m}
res['model_ren_mean'] = {lab: mean(res['model_ren'], lab) for lab, _ in REN}
json.dump(res, open(out_json, 'w'), indent=1)
L = ['# exu dynamic power split', '',
     'Shares of exu dynamic power (%). (a) McPAT print_level 5, team mcpat_p2, 10 evenly spaced base records per app, 16 cores summed '
     '(McPAT Execution Unit runtime dynamic). (b) Team energy model (problem2 p2_energy, the power bound.py heats with), all base '
     'records 0..n-2, by event group; model exu = McPAT exu + 1/5 of McPAT pipeline-register power + a constant P0 (0.5255 W/core).', '',
     '## (a) McPAT sub-units', '',
     '| app | exu W/core | ' + ' | '.join(labs_mc) + ' | scheduler (IQ+fpIQ+ROB) | RF (int+fp) |',
     '| --- | --- | ' + ' | '.join('---' for _ in labs_mc) + ' | --- | --- |']
for a in APPS:
    r = res['mcpat'][a]
    L.append(f"| {a} | {r['exu_W_per_core']:.3f} | " + ' | '.join(f"{100 * r['share'][l]:.1f}" for l in labs_mc)
             + f" | {100 * r['scheduler_share']:.1f} | {100 * r['rf_share']:.1f} |")
L.append('| **mean** | | ' + ' | '.join(f"**{100 * res['mcpat_mean'][l]:.1f}**" for l in labs_mc)
         + f" | **{100 * sum(res['mcpat'][a]['scheduler_share'] for a in APPS) / 8:.1f}** | **{100 * sum(res['mcpat'][a]['rf_share'] for a in APPS) / 8:.1f}** |")
L += ['', '## (b) Energy model event groups', '', '| group | ' + ' | '.join(APPS) + ' | mean |', '| --- | ' + ' | '.join('---' for _ in APPS) + ' | --- |']
for l in labs_m:
    L.append(f'| {l} | ' + ' | '.join(f"{100 * res['model'][a]['share'][l]:.1f}" for a in APPS) + f" | **{100 * res['model_mean'][l]:.1f}** |")
L.append('| exu W/core | ' + ' | '.join(f"{res['model'][a]['exu_W_per_core']:.3f}" for a in APPS) + ' | |')
L += ['', '## (c) ren in the energy model (for item 1)', '', '| group | ' + ' | '.join(APPS) + ' | mean |', '| --- | ' + ' | '.join('---' for _ in APPS) + ' | --- |']
for l, _ in REN:
    L.append(f'| {l} | ' + ' | '.join(f"{100 * res['model_ren'][a]['share'][l]:.1f}" for a in APPS) + f" | **{100 * res['model_ren_mean'][l]:.1f}** |")
L.append('| ren W/core | ' + ' | '.join(f"{res['model_ren'][a]['ren_W_per_core']:.3f}" for a in APPS) + ' | |')
open(out_md, 'w').write('\n'.join(L) + '\n')
print('\n'.join(L))
