"""Matrix and guest-output checks needed before admitting a configuration to comparison."""
import json
import os
from pathlib import Path
import tempfile
import shutil
import unittest

from scripts.experiment_matrix import rows
from scripts.run_parsec import validate_output
from problem1.gem5_to_mcpat import Mapping
from problem1.mcpat_to_hotspot import convert, validate_floorplan

PROJECT = Path(__file__).resolve().parents[1]
NEEDS_RESULTS = unittest.skipUnless((PROJECT/'results').is_dir(),
                                    'needs the local experiment data in results/ (not in the repository)')


class SweepTests(unittest.TestCase):
    def test_canneal_scientific_notation_is_not_truncated(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/'benchmark.log').write_text('PARSEC Benchmark Suite Version 3.0\n[HOOKS] Entering ROI\n[HOOKS] Leaving ROI\nThreadcount: 4\nFinal routing is: 9.26911e+06\n')
            self.assertEqual(validate_output(p,'canneal',4)['routing_cost'],9269110)

    @NEEDS_RESULTS

    def test_blackscholes_original_output_and_nonfinite_rejection(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/'benchmark.log').write_text('PARSEC Benchmark Suite Version 3.0\n[HOOKS] Entering ROI\n[HOOKS] Leaving ROI\n')
            shutil.copyfile(PROJECT/'results/pilot/20261025-201536-618041/gem5/blackscholes-prices.txt',p/'prices.txt')
            checked=validate_output(p,'blackscholes',1)
            self.assertEqual(checked['prices'],4096)
            self.assertEqual(checked['negative_prices'],4)
            lines=(p/'prices.txt').read_text().splitlines();lines[1]='nan'
            (p/'prices.txt').write_text('\n'.join(lines))
            with self.assertRaisesRegex(ValueError,'Invalid option price'):
                validate_output(p,'blackscholes',1)

    def test_two_baselines_and_shared_center(self):
        matrix=list(rows(json.loads((PROJECT/'configs/experiments.json').read_text())))
        self.assertEqual(len(matrix),24)
        self.assertEqual(len({row[5] for row in matrix}),20)
        for workload in ['blackscholes','canneal','freqmine','streamcluster']:
            center=[r for r in matrix if r[5]==f'{workload}_c4_w4']
            self.assertEqual({r[6] for r in center},{f'{workload}_c1_w4',f'{workload}_c4_w2'})

    def test_only_documented_suppressed_counters_default_to_zero(self):
        mapping=Mapping({})
        self.assertEqual(mapping.count('board.processor.detailed0.core.rename.fpLookups'),0)
        self.assertEqual(mapping.count('board.processor.detailed0.core.quiesceCycles'),0)
        self.assertEqual(len(mapping.audit),2)
        with self.assertRaisesRegex(ValueError,'Missing required counter'):
            mapping.count('board.processor.detailed0.core.rob.reads')

    def test_freqmine_requires_counts_not_just_completion_message(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'benchmark.log'
            prefix='PARSEC Benchmark Suite Version 3.0\n[HOOKS] Entering ROI\n[HOOKS] Leaving ROI\n'
            suffix='the data preparation cost 1 seconds, the FPgrowth cost 2 seconds\n'
            p.write_text(prefix+suffix)
            with self.assertRaisesRegex(ValueError,'itemset counts'):
                validate_output(Path(d),'freqmine',4)
            p.write_text(prefix+'120\n42\n3\n'+suffix)
            self.assertEqual(validate_output(Path(d),'freqmine',4)['itemset_counts_by_length'],[120,42,3])

    def test_streamcluster_requires_weight_conservation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/'benchmark.log').write_text('PARSEC Benchmark Suite Version 3.0\n[HOOKS] Entering ROI\n[HOOKS] Leaving ROI\n')
            coordinates=' '.join(['0.5']*32)
            (p/'output.txt').write_text(f'3\n4095\n{coordinates}\n')
            with self.assertRaisesRegex(ValueError,'weights'):
                validate_output(p,'streamcluster',4)
            (p/'output.txt').write_text(f'3\n4096\n{coordinates}\n')
            self.assertEqual(validate_output(p,'streamcluster',4)['total_weight'],4096)

    @NEEDS_RESULTS

    def test_synthetic_topologies_tile_and_preserve_real_mcpat_area(self):
        base=PROJECT/'results/verification/sweep-preflight/shapes'
        model=json.loads((PROJECT/'configs/power_thermal.json').read_text())
        tool=Path(os.environ.get('TOOL_ROOT',Path.home()/'projects/swe3021-toolchain'))/'hotspot'
        for cores,width in [(1,4),(4,2),(4,8),(8,4)]:
            with self.subTest(cores=cores,width=width), tempfile.TemporaryDirectory() as d:
                power=convert(base/f'c{cores}_w{width}'/'mcpat.log',model,tool,Path(d),cores)
                self.assertEqual(len(power['floorplan']),cores+2)
                w,h=validate_floorplan(power['floorplan'])
                self.assertAlmostEqual(w*h*1e6,power['sum_area_mm2'],places=7)
                self.assertLess(max(w,h),.03)


if __name__=='__main__':unittest.main()
