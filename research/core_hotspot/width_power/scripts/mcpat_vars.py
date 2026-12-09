"""McPAT width variants for the rename / issue width study (task_26bc8637abbe, part A).

Per reference record (an HF team per-record McPAT input made by p2_mcpat.convert)
McPAT is run with the width parameters changed in all 16 cores, nothing else:
  w8       as is (also run with the original mcpat_p2 binary: same numbers expected)
  D<W>     decode_width W                                (int RAT/free-list ports + DCL + decode lanes of the pipeline regs)
  G<W>     env MCPAT_DCL_W=W only                        (rename dependency-check comparators of a W-wide group, every array still 8 ports)
  R<W>     decode_width W, fp_issue_width W               (McPAT fp RAT/free list ports = fp_issue_width: full rename width W)
  I<W>     issue_width, peak_issue_width, fp_issue_width W (= gem5 issueWidth, as problem1/gem5_to_mcpat maps it)
  RI<W>    R<W> + I<W>
  Iiw<W> / Ipk<W> / Ifp<W>   issue_width / peak_issue_width / fp_issue_width alone (attribution)
The event statistics are the same in every variant, so a unit's runtime-dynamic
ratio to w8 is its energy-per-event ratio (and of the per-cycle part).
usage: mcpat_vars.py <out dir> <name>=<mcpat.xml> ...
"""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
NEW = HERE / 'mcpat_src/mcpat'
ORIG = Path.home() / 'projects/swe3021-toolchain/mcpat_p2/mcpat'
PARAMS = {'D': {'decode_width'}, 'R': {'decode_width', 'fp_issue_width'},
          'I': {'issue_width', 'peak_issue_width', 'fp_issue_width'},
          'RI': {'decode_width', 'issue_width', 'peak_issue_width', 'fp_issue_width'},
          'Iiw': {'issue_width'}, 'Ipk': {'peak_issue_width'}, 'Ifp': {'fp_issue_width'}, 'G': set()}
VARIANTS = ['w8', 'w8orig'] + [f'{k}{w}' for k in PARAMS for w in (6, 4)]
UNITS = ['Instruction Fetch Unit', 'Renaming Unit', 'Load Store Unit', 'Memory Management Unit', 'Execution Unit', 'L2']
SUBS = ['Instruction Decoder', 'Int Front End RAT with 0 internal checkpoints', 'FP Front End RAT with 0 internal checkpoints',
        'Free List', 'Int Retire RAT', 'FP Retire RAT', 'FP Free List', 'Register Files', 'Integer RF', 'Floating Point RF',
        'Instruction Scheduler', 'Instruction Window', 'FP Instruction Window', 'ROB', 'Integer ALUs (Count: 4 )',
        'Floating Point Units (FPUs) (Count: 2 )', 'Complex ALUs (Mul/Div) (Count: 1 )', 'Results Broadcast Bus', 'Core']


def parse(text):
    """{heading: {Area, Leakage, Runtime Dynamic, Peak Dynamic}} summed over the 16 cores."""
    out, cur, vals = {}, None, {}
    def flush():
        if cur in SUBS + UNITS and vals:
            d = out.setdefault(cur, {'n': 0, 'Area': 0.0, 'Leakage': 0.0, 'Runtime Dynamic': 0.0, 'Peak Dynamic': 0.0})
            d['n'] += 1
            d['Area'] += vals.get('Area', vals.get('Area Overhead', 0.0))
            d['Leakage'] += vals.get('Subthreshold Leakage', 0.0) + vals.get('Gate Leakage', 0.0)
            d['Runtime Dynamic'] += vals.get('Runtime Dynamic', 0.0)
            d['Peak Dynamic'] += vals.get('Peak Dynamic', 0.0)
    for line in text.splitlines():
        s = line.strip()
        m = re.fullmatch(r'(Area|Area Overhead|Peak Dynamic|Subthreshold Leakage|Gate Leakage|Runtime Dynamic)\s*=\s*(\S+)\s+(W|mm\^2)', s)
        if m:
            vals[m.group(1)] = float(m.group(2)); continue
        if s.endswith(':') and '=' not in s:
            flush(); cur, vals = s[:-1].strip(), {}
    flush()
    for k, d in out.items():
        assert d['n'] == 16, (k, d['n'])
    return out


def job(arg):
    name, xml, var, outdir = arg
    d = outdir / name / var; d.mkdir(parents=True, exist_ok=True)
    text = Path(xml).read_text()
    kind, w = (re.match(r'([A-Za-z]+)(\d)', var).groups() if var[0] != 'w' else (None, None))
    env = dict(os.environ)
    if kind == 'G':
        env['MCPAT_DCL_W'] = w
    for p in PARAMS.get(kind, ()):
        text, n = re.subn(rf'(<param name="{p}" value=")\d+(")', rf'\g<1>{w}\2', text)
        assert n == 16, (p, n)
    (d / 'mcpat.xml').write_text(text)
    log = d / 'mcpat.log'
    if not log.exists() or 'Renaming Unit' not in log.read_text():
        with open(log, 'w') as f:
            subprocess.run([str(ORIG if var == 'w8orig' else NEW), '-infile', 'mcpat.xml', '-print_level', '5'],
                           cwd=d, stdout=f, stderr=subprocess.STDOUT, check=True, env=env)
    return name, var, parse(log.read_text())


outdir = Path(sys.argv[1]); outdir.mkdir(parents=True, exist_ok=True)
refs = dict(a.split('=', 1) for a in sys.argv[2:])
jobs = [(n, x, v, outdir) for n, x in refs.items() for v in VARIANTS]
res = {}
with ThreadPoolExecutor(int(os.environ.get('JOBS', 12))) as ex:
    for n, v, r in ex.map(job, jobs):
        res.setdefault(n, {'xml': refs[n]})[v] = r
json.dump(res, open(outdir / 'mcpat_vars.json', 'w'), indent=1)
print('ok', len(jobs))
