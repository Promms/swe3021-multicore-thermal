"""Step 1 structure check: 16 timing cores in SE mode, each runs array_walk.

Run: build/X86_P2/gem5.opt -d <outdir> se_check.py two|three <array_walk binary> [bytes passes]

two: MESITwoLevelMesh, three: MESIThreeLevelMesh (L2 256 KiB 8-way).
Only core 0 walks the array; the others read one line. When 16 processes
fault pages in lockstep, each gets every 16th physical page, so its array
lands in a quarter of the L1 sets and the L1 check fails for that reason.

Requester check of the FG-DVFS controller (plan step 8-4): WALKER=k puts the
array walk on core k, FG=1 adds the controller with the WaFFLe clock points;
at the end FG_REQ prints the LLC fetches the controller gave each core and the
fetches the LLC banks counted.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from gem5.components.boards.simple_board import SimpleBoard
from gem5.components.memory import SingleChannelDDR4_2400
from gem5.components.processors.cpu_types import CPUTypes
from gem5.components.processors.simple_processor import SimpleProcessor
from gem5.isas import ISA
from gem5.resources.resource import BinaryResource
from gem5.simulate.simulator import Simulator

levels, binary = sys.argv[1], sys.argv[2]
args = sys.argv[3:] or ['32768', '100']
# Router and link latency for the latency calibration runs
noc = dict(router_latency=int(os.environ.get('RUBY_ROUTER_LATENCY', 1)),
           link_latency=int(os.environ.get('RUBY_LINK_LATENCY', 1)))

if levels == 'two':
    from mesi_two_level_mesh import MESITwoLevelMesh
    hierarchy = MESITwoLevelMesh(l1i_size='64KiB', l1i_assoc=4, l1d_size='64KiB',
                                 l1d_assoc=4, l2_size='1MiB', l2_assoc=16, **noc)
else:
    from mesi_three_level_mesh import MESIThreeLevelMesh
    hierarchy = MESIThreeLevelMesh(l1i_size='64KiB', l1i_assoc=4, l1d_size='64KiB',
                                   l1d_assoc=4, l2_size='256KiB', l2_assoc=8,
                                   l3_size='1MiB', l3_assoc=16, **noc,
                                   l1_to_l2_latency=int(os.environ.get('L1_L2_LAT', 6)),
                                   l3_response_latency=int(os.environ.get('L3_RESP', 2)))
# O3 for the pointer-chase latency check: there one iteration is one load-to-use
cpu = CPUTypes.O3 if os.environ.get('CPU') == 'o3' else CPUTypes.TIMING
processor = SimpleProcessor(cpu_type=cpu, isa=ISA.X86, num_cores=16)
if cpu == CPUTypes.O3:
    from p2_core import configure_core
    for core in processor.get_cores():
        configure_core(core.get_simobject())
board = SimpleBoard(
    clk_freq='3GHz',
    processor=processor,
    memory=SingleChannelDDR4_2400('2GiB'),
    cache_hierarchy=hierarchy,
)
walker = int(os.environ.get('WALKER', 0))
fg = os.environ.get('FG') == '1'
if fg:
    from m5.objects import DerivedClockDomain, FgDvfsController, P2ClockDomain, VoltageDomain
    from problem2.p2_thermal import FG_POINT, POINTS
    cpus = [core.get_simobject() for core in processor.get_cores()]
    for i, c in enumerate(cpus):
        c.clk_domain = P2ClockDomain(
            clock=[f'{mhz}MHz' for mhz, _ in (POINTS[0], FG_POINT)], domain_id=i,
            voltage_domain=VoltageDomain(voltage=[f'{v}V' for _, v in (POINTS[0], FG_POINT)]))
        for apic in c.interrupts:
            apic.clk_domain = DerivedClockDomain(clk_domain=board.clk_domain, clk_divider=16)
    board.fg_dvfs = FgDvfsController(domains=[c.clk_domain for c in cpus], cpus=cpus)
board.set_se_multi_binary_workload(
    binaries=[BinaryResource(local_path=binary) for _ in range(16)],
    arguments=[args if i == walker else ['64', '1'] for i in range(16)],
)
Simulator(board=board).run()
if fg:
    bpc = hierarchy.ruby_system.bank_power
    print('FG_REQ ' + json.dumps({'walker': walker,
                                  'misses': [board.fg_dvfs.misses(c) for c in range(16)],
                                  'bank_fetches': [bpc.fetches(b) for b in range(16)]}), flush=True)
