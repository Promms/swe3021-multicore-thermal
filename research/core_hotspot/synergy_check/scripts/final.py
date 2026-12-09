"""Go/no-go numbers -> summary.json (reads the per-item summaries in this folder)."""
import json
T = json.load(open('summary_thermal.json')); X = json.load(open('exu_summary.json')); S = json.load(open('stats_summary.json'))
F = json.load(open('measured/dcl_fit.json'))
APPS = list(T['base'])
mean = lambda v: sum(v) / len(v)
g, gd = T['grid'], T['grid_dcl']
d = lambda grid, key, ref, k='sp': mean([grid[key][a][k] - ref[a][k] for a in APPS])
slope = {'stock_exu_K_per_pct': d(g, 'r0e20', T['base']) / 20, 'stock_ren_K_per_pct': d(g, 'r40e0', T['base']) / 40,
         'corr_exu_K_per_pct': d(gd, 'r0e20', T['dcl_base']) / 20, 'corr_ren_K_per_pct': d(gd, 'r40e0', T['dcl_base']) / 40}
mm = X['model_mean']
wake = mm['int IQ wakeup'] + mm['fp IQ wakeup']; rfr = mm['int RF read'] + mm['fp RF read']
iq_all = X['mcpat_mean']['int IQ'] + X['mcpat_mean']['fp IQ']
e_rat = 2.910e-11 - F['ref_bits40']['e_dcl_per_read_J']          # model rename_reads coefficient minus DCL
rr = X['model_ren_mean']['RAT read incl. DCL (int)'] + X['model_ren_mean']['RAT read incl. DCL (fp)']   # share of stock ren
f_dcl = F['ref_bits40']['e_dcl_per_read_J'] / 2.910e-11
rat_arr_stock = rr * (1 - f_dcl)                       # RAT array read share of stock ren
rat_arr_corr = rat_arr_stock / (1 - rr * f_dcl)         # same energy as a share of corrected ren (corrected DCL ~0)
B = (0.3, 0.5)                                          # assumed share of RAT reads bypassed (intra-group sources)
exu_lo, exu_hi = 100 * (0.9 * wake + 0.25 * rfr), 100 * (0.9 * wake + 0.5 * rfr)
exu_loose = 100 * (0.9 * iq_all + rfr)
ren_cut = {'stock_naive_pct': [100 * rr * b for b in B], 'stock_dcl_on_all_lookups_pct': [100 * rat_arr_stock * b for b in B],
           'corrected_pct': [100 * rat_arr_corr * b for b in B]}
combo = {'corrected_K': [ren_cut['corrected_pct'][i] * slope['corr_ren_K_per_pct'] + [exu_lo, exu_hi][i] * slope['corr_exu_K_per_pct'] for i in (0, 1)],
         'stock_dcl_on_all_lookups_K': [ren_cut['stock_dcl_on_all_lookups_pct'][i] * slope['stock_ren_K_per_pct'] + [exu_lo, exu_hi][i] * slope['stock_exu_K_per_pct'] for i in (0, 1)],
         'stock_naive_K': [ren_cut['stock_naive_pct'][i] * slope['stock_ren_K_per_pct'] + [exu_lo, exu_hi][i] * slope['stock_exu_K_per_pct'] for i in (0, 1)],
         'corrected_loose_upper_K': 100 * rat_arr_corr * slope['corr_ren_K_per_pct'] + exu_loose * slope['corr_exu_K_per_pct'],
         'assumed_bypass_share': B, 'assumed_rf_read_skip': (0.25, 0.5), 'iq_wakeup_cut': 0.9}
out = {'slopes': slope, 'ren_cut_from_rat_bypass': ren_cut, 'combo_expected_d_peak': combo,
       'dcl': {'e_dcl_per_read_J': F['ref_bits40']['e_dcl_per_read_J'], 'e_rat_read_J': e_rat,
               'r_fit': F['r_fit'], 'mean_d_steady_peak_K': d({'x': T['dcl_base']}, 'x', T['base']),
               'mean_d_tr_peak_K': d({'x': T['dcl_base']}, 'x', T['base'], 'tp'),
               'hottest_after': {a: T['dcl_base'][a]['blk'] for a in APPS}},
       'exu_pct': {'iq_wakeup_model': 100 * wake, 'rf_read_model': 100 * rfr, 'iq_total_mcpat': 100 * iq_all,
                   'combo_exu_cut_pct_range': [exu_lo, exu_hi], 'combo_exu_cut_pct_loose_upper': exu_loose},
       'squash_hf_mean': {'decoded_minus_committed': mean([S['hf'][a]['squash_decoded_minus_committed'] for a in APPS]),
                          'undone_maps': mean([S['hf'][a]['squash_undone_maps'] for a in APPS])}}
json.dump(out, open('summary.json', 'w'), indent=1)
print(json.dumps(out, indent=1))
