"""Checks use the saved pilot and exercise rejection of corrupt inputs."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET

from problem1.gem5_to_mcpat import Mapping, convert, read_stats
from problem1.mcpat_to_hotspot import parse_power, validate_floorplan, validate_inputs

PROJECT = Path(__file__).resolve().parents[1]
NEEDS_RESULTS = unittest.skipUnless((PROJECT/'results').is_dir(),
                                    'needs the local experiment data in results/ (not in the repository)')
PILOT = PROJECT/'results/pilot/20261025-201536-618041'
TOOL_ROOT = Path(os.environ.get('TOOL_ROOT', Path.home()/'projects/swe3021-toolchain'))
TEMPLATE = TOOL_ROOT/'mcpat/ProcessorDescriptionFiles/Xeon.xml'
SUCCESS = PROJECT/'results/integrated/20261025-212628-186335'


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def converted(self, pilot=PILOT):
        return convert(pilot, PROJECT/'configs/power_thermal_generic45.json', TEMPLATE, self.folder,
                       PROJECT/'configs/core_gem5_default.json')

    def copied_pilot(self):
        target = self.folder/'pilot'; (target/'gem5').mkdir(parents=True)
        for name in ['summary.json','metadata.json','gem5/config.json','gem5/roi-stats.txt','gem5/phases.json']:
            shutil.copyfile(PILOT/name,target/name)
        return target

    @NEEDS_RESULTS

    def test_real_roi_time_and_microop_semantics(self):
        normalized = self.converted()
        self.assertEqual(normalized['roi_ticks'],17621702658)
        self.assertAlmostEqual(normalized['roi_seconds'],.017621702658,places=14)
        tree = ET.parse(self.folder/'mcpat.xml')
        cores = tree.findall(".//component[@name='core0']")
        self.assertEqual(len(cores),1)
        stat = lambda name: float(cores[0].find(f"stat[@name='{name}']").get('value'))
        self.assertEqual(stat('committed_instructions'),63450838)
        self.assertEqual(stat('total_instructions'),65172106)
        self.assertNotEqual(stat('committed_instructions'),34339634)
        self.assertEqual(stat('committed_int_instructions')+stat('committed_fp_instructions'),stat('committed_instructions'))
        self.assertEqual(stat('busy_cycles')+stat('idle_cycles'),52918026)
        audit = json.loads((self.folder/'mapping-audit.json').read_text())
        for component in tree.iter('component'):
            for field in component.findall('stat'):
                key = f"{component.get('id')}/stat/{field.get('name')}"
                self.assertIn(key,audit)
                self.assertNotIn('Inherited',audit[key]['rule'])

    @NEEDS_RESULTS

    def test_roi_event_mismatch_rejected(self):
        pilot = self.copied_pilot()
        path = pilot/'gem5/phases.json'
        events = json.loads(path.read_text()); events[2]['sim_tick'] += 1
        path.write_text(json.dumps(events))
        with self.assertRaisesRegex(ValueError,'ROI events'):
            self.converted(pilot)

    @NEEDS_RESULTS

    def test_completed_sweep_including_unclosed_idle_intervals(self):
        base = PROJECT/'results/sweep/20261025-threewidth/runs'
        expected = {'blackscholes_c4_w4':[371695,0,0,2880761],
                    'streamcluster_c4_w4':[1278346,543936,0,942464],
                    'blackscholes_c1_w4':[0], 'canneal_c1_w4':[0],
                    'canneal_c4_w4':[0,0,0,0], 'freqmine_c4_w4':[0,0,0,0]}
        for key, residuals in expected.items():
            with self.subTest(run=key):
                normalized = self.converted(base/key)
                self.assertEqual([c['unaccounted_cycles_modeled_idle'] for c in normalized['cores']],residuals)
                tree = ET.parse(self.folder/'mcpat.xml')
                for c in normalized['cores']:
                    self.assertEqual(c['active_cycles']+c['idle_cycles'],normalized['cycles'])
                    self.assertGreaterEqual(c['idle_cycles'],c['quiesce_cycles'])
                    component = tree.find(f".//component[@name='{c['id']}']")
                    self.assertEqual(float(component.find("stat[@name='busy_cycles']").get('value')),c['active_cycles'])
                    self.assertEqual(float(component.find("stat[@name='idle_cycles']").get('value')),c['idle_cycles'])

    @NEEDS_RESULTS

    def test_recorded_cycles_exceeding_roi_rejected(self):
        pilot = self.copied_pilot(); path = pilot/'gem5/roi-stats.txt'
        lines = path.read_text().splitlines()
        path.write_text('\n'.join('board.processor.detailed0.core.numCycles 999999999999' if line.startswith(
            'board.processor.detailed0.core.numCycles ') else line for line in lines))
        with self.assertRaisesRegex(ValueError,'recorded cycles exceed ROI'):
            self.converted(pilot)

    @NEEDS_RESULTS

    def test_three_width_policy_maps_decode_and_rejects_changed_writeback(self):
        # Synthetic configuration mutation tests mapping, never hardware performance.
        pilot = self.copied_pilot()
        fixed = dict(decodeWidth=8,renameWidth=8,dispatchWidth=8,wbWidth=8)
        path = pilot/'metadata.json'; meta = json.loads(path.read_text())
        meta.update(width_parameters=['fetchWidth','issueWidth','commitWidth'],fixed_widths=fixed)
        path.write_text(json.dumps(meta))
        path = pilot/'gem5/config.json'; config = json.loads(path.read_text())
        cores = config['board']['processor']['detailed']
        for core in cores:core['core'].update(fixed)
        path.write_text(json.dumps(config))
        self.converted(pilot)
        tree = ET.parse(self.folder/'mcpat.xml')
        core = tree.find(".//component[@name='core0']")
        self.assertEqual(core.find("param[@name='decode_width']").get('value'),'8')
        self.assertEqual(core.find("param[@name='issue_width']").get('value'),'4')
        cores[0]['core']['wbWidth']=4
        path.write_text(json.dumps(config))
        with self.assertRaisesRegex(ValueError,'Fixed pipeline widths changed'):
            self.converted(pilot)

    @NEEDS_RESULTS

    def test_missing_required_counter_rejected(self):
        pilot = self.copied_pilot(); path = pilot/'gem5/roi-stats.txt'
        path.write_text('\n'.join(line for line in path.read_text().splitlines()
                                  if not line.startswith('board.processor.detailed0.core.rob.reads ')))
        with self.assertRaisesRegex(ValueError,'Missing required counter'):
            self.converted(pilot)

    def test_single_row_vector_total_uses_that_row(self):
        bus = 'board.cache_hierarchy.l3bus.pktCount'
        one = Mapping({bus+'_l2.mem_side_port::l3.cpu_side_port':7.0})
        self.assertEqual(one.count(bus+'::total'),7.0)
        two = Mapping({bus+'_l2a::l3':7.0, bus+'_l2b::l3':5.0})
        with self.assertRaisesRegex(ValueError,'Missing required counter'):
            two.count(bus+'::total')

    @NEEDS_RESULTS

    def test_multiple_stats_blocks_rejected(self):
        path = self.folder/'stats.txt'; text = (PILOT/'gem5/roi-stats.txt').read_text()
        path.write_text(text+text)
        with self.assertRaisesRegex(ValueError,'one complete ROI'):
            read_stats(path)

    @NEEDS_RESULTS

    def test_nonfinite_activity_rejected(self):
        pilot = self.copied_pilot(); path = pilot/'gem5/roi-stats.txt'
        lines = path.read_text().splitlines()
        path.write_text('\n'.join('board.processor.detailed0.core.rob.reads nan' if line.startswith(
            'board.processor.detailed0.core.rob.reads ') else line for line in lines))
        with self.assertRaisesRegex(ValueError,'Invalid counter'):
            self.converted(pilot)

    def test_mcpat_zero_exit_without_results_rejected(self):
        with self.assertRaisesRegex(ValueError,'Expected one section'):
            parse_power('The value of homogeneous_L1Directories is not correct!', 4)

    @NEEDS_RESULTS

    def test_component_accounting_catches_doubled_core(self):
        text = (SUCCESS/'mcpat.log').read_text()
        value = parse_power(text, 4)
        self.assertAlmostEqual(sum(c['total_w'] for c in value['components']),93.5842071,places=7)
        text = text.replace('Runtime Dynamic = 9.26172 W','Runtime Dynamic = 18.52344 W',1)
        with self.assertRaisesRegex(ValueError,'accounting mismatch'):
            parse_power(text, 4)

    @NEEDS_RESULTS

    def test_floorplan_overlap_rejected(self):
        blocks = json.loads((SUCCESS/'components.json').read_text())['floorplan']
        blocks[1]['x_m'] = 0
        with self.assertRaisesRegex(ValueError,'Overlapping blocks'):
            validate_floorplan(blocks)

    @NEEDS_RESULTS

    def test_unknown_or_duplicated_power_columns_rejected(self):
        for bad in ['wrong','core1']:
            trace = self.folder/'trace'; trace.write_text((SUCCESS/'roi-average.ptrace').read_text().replace('core0',bad,1))
            with self.assertRaisesRegex(ValueError,'names differ'):
                validate_inputs(SUCCESS/'chip.flp',trace)

    @NEEDS_RESULTS

    def test_power_column_order_is_not_identity(self):
        blocks, powers = validate_inputs(SUCCESS/'chip.flp',SUCCESS/'reordered.ptrace')
        self.assertEqual(len(blocks),6)
        self.assertAlmostEqual(powers['core0'],21.629431,places=7)

    @NEEDS_RESULTS

    def test_leakage_temperature_override_reaches_mcpat_xml(self):
        convert(PILOT, PROJECT/'configs/power_thermal_generic45.json', TEMPLATE, self.folder,
                PROJECT/'configs/core_gem5_default.json', temperature=310)
        system = ET.parse(self.folder/'mcpat.xml').getroot().find('component')
        self.assertEqual(system.find("param[@name='temperature']").get('value'), '310')


class LeakageFeedbackTests(unittest.TestCase):
    def test_mcpat_kelvin_rounds_to_grid_and_clamps(self):
        from scripts.integrate_pilot import mcpat_kelvin
        feedback = json.loads((PROJECT/'configs/power_thermal.json').read_text())['leakage_feedback']
        self.assertEqual(mcpat_kelvin(334.6, feedback), (330, False))
        self.assertEqual(mcpat_kelvin(336.0, feedback), (340, False))
        self.assertEqual(mcpat_kelvin(301.7, feedback), (300, False))
        self.assertEqual(mcpat_kelvin(291.0, feedback), (300, True))
        self.assertEqual(mcpat_kelvin(431.0, feedback), (400, True))


if __name__ == '__main__':
    unittest.main()
