"""Problem 1: identical fresh boot and ROI policy for every PARSEC configuration.

The simulated system comes entirely from two input files passed by scripts/run_parsec.py:
--core-config (core, functional units, caches, memory, clock) and --experiments (allowed
workloads, core counts and widths, and which pipeline widths vary or stay fixed).
"""
import argparse
import json
from pathlib import Path
import shutil
import time

import m5
import m5.objects
from m5.objects import FUDesc, FUPool, L2XBar, OpDesc
from m5.params import NULL
import gem5.components.memory as gem5_memory
from gem5.components.boards.mem_mode import MemMode
from gem5.components.boards.x86_board import X86Board
from gem5.components.cachehierarchies.classic.caches import l1dcache, l1icache, l2cache
from gem5.components.cachehierarchies.classic.private_l1_shared_l2_cache_hierarchy import PrivateL1SharedL2CacheHierarchy
from gem5.components.processors.cpu_types import CPUTypes
from gem5.components.processors.simple_core import SimpleCore
from gem5.components.processors.switchable_processor import SwitchableProcessor
from gem5.isas import ISA
from gem5.resources.resource import DiskImageResource, KernelResource
from gem5.simulate.exit_event import ExitEvent
from gem5.simulate.simulator import Simulator

CACHE_CLASSES = {'L1ICache': l1icache.L1ICache, 'L1DCache': l1dcache.L1DCache, 'L2Cache': l2cache.L2Cache}
# gem5's own default O3 pool; a configured pool must cover the same op classes.
DEFAULT_UNITS = ['IntALU', 'IntMultDiv', 'FP_ALU', 'FP_MultDiv', 'SIMD_Unit', 'Matrix_Unit',
                 'System_Unit', 'PredALU', 'ReadPort', 'WritePort', 'RdWrPort']


def op_classes(units):
    return {str(op.opClass) for unit in units if int(unit.count) > 0 for op in unit.opList}


def build_fu_pool(spec):
    pool = [FUDesc(count=unit['count'], opList=[OpDesc(opClass=name, opLat=lat, pipelined=pipelined)
                                                for name, lat, pipelined in unit['ops']]) for unit in spec]
    default = [getattr(m5.objects, name)() for name in DEFAULT_UNITS]
    assert op_classes(pool) == op_classes(default), 'FU pool must cover every op class of the gem5 default pool'
    return FUPool(FUList=pool)


def configure_core(core, spec, experiments, width):
    for name, value in spec['o3'].items():
        setattr(core, name, value)
    for name in experiments['width_parameters']:
        setattr(core, name, width)
    for name, value in experiments['fixed_widths'].items():
        setattr(core, name, value)
    if spec['iq_entries'] is not None:
        core.instQueues[0].numEntries = spec['iq_entries']
    if spec['fu_pool'] is not None:
        core.instQueues[0].fuPool = build_fu_pool(spec['fu_pool'])
    predictor = core.branchPred.conditionalBranchPred
    assert type(predictor).__name__ == spec['conditional_branch_predictor']['type'], 'Unexpected branch predictor type'
    for name, value in spec['conditional_branch_predictor']['params'].items():
        setattr(predictor, name, value)
    if spec['itlb_entries'] is not None:
        core.mmu.itb.size = spec['itlb_entries']
    if spec['dtlb_entries'] is not None:
        core.mmu.dtb.size = spec['dtlb_entries']


def build_cache(spec):
    cache = CACHE_CLASSES[spec['gem5_class']](**spec['params'])
    for name, value in spec.get('set', {}).items():
        setattr(cache, name, value)
    if spec['prefetcher'] == 'none':
        cache.prefetcher = NULL
    else:
        assert spec['prefetcher'] == 'default', 'prefetcher must be "none" or "default"'
    return cache


def make_bus(level):
    return L2XBar(width=level['bus_width']) if 'bus_width' in level else L2XBar()


class ConfiguredCacheHierarchy(PrivateL1SharedL2CacheHierarchy):
    """Private L1I/L1D, then the configured private and shared levels in order."""

    def __init__(self, spec):
        caches = spec['caches']
        super().__init__(l1d_size=caches['l1d']['params']['size'], l1i_size=caches['l1i']['params']['size'],
                         l2_size=caches['levels'][0]['params']['size'])
        scopes = [level['scope'] for level in caches['levels']]
        assert scopes == sorted(scopes, key=['private', 'shared'].index), 'Private levels must precede shared levels'
        assert scopes.count('private') <= 1, 'At most one private level below L1 is supported'
        self._spec = caches

    def incorporate_cache(self, board):
        board.connect_system_port(self.membus.cpu_side_ports)
        for _, port in board.get_mem_ports():
            self.membus.mem_side_ports = port
        n = board.get_processor().get_num_cores()
        spec = self._spec
        l1i = [build_cache(spec['l1i']) for _ in range(n)]
        l1d = [build_cache(spec['l1d']) for _ in range(n)]
        setattr(self, spec['l1i']['gem5_name'], l1i)
        setattr(self, spec['l1d']['gem5_name'], l1d)
        private = [level for level in spec['levels'] if level['scope'] == 'private']
        shared = [level for level in spec['levels'] if level['scope'] == 'shared']
        shared_buses, shared_caches = [], []
        for level in shared:
            bus, cache = make_bus(level), build_cache(level)
            setattr(self, level['bus'], bus)
            setattr(self, level['gem5_name'], cache)
            shared_buses.append(bus)
            shared_caches.append(cache)
        first_shared = shared_buses[0].cpu_side_ports if shared_buses else self.membus.cpu_side_ports
        if private:
            buses = [make_bus(private[0]) for _ in range(n)]
            caches = [build_cache(private[0]) for _ in range(n)]
            setattr(self, private[0]['bus'], buses)
            setattr(self, private[0]['gem5_name'], caches)
        if board.has_coherent_io():
            self._setup_io_cache(board)
        for i, cpu in enumerate(board.get_processor().get_cores()):
            near = buses[i].cpu_side_ports if private else first_shared
            cpu.connect_icache(l1i[i].cpu_side)
            cpu.connect_dcache(l1d[i].cpu_side)
            l1i[i].mem_side = near
            l1d[i].mem_side = near
            if private:
                buses[i].mem_side_ports = caches[i].cpu_side
                caches[i].mem_side = first_shared
            if cpu.has_mmu() and cpu.get_mmu().walkerPorts():
                cpu.connect_walker_ports(near, near)
            cpu.connect_interrupt(self.membus.mem_side_ports, self.membus.cpu_side_ports)
        for k, (bus, cache) in enumerate(zip(shared_buses, shared_caches)):
            bus.mem_side_ports = cache.cpu_side
            cache.mem_side = shared_buses[k + 1].cpu_side_ports if k + 1 < len(shared_buses) else self.membus.cpu_side_ports


parser = argparse.ArgumentParser()
parser.add_argument('--workload', required=True)
parser.add_argument('--cores', type=int, required=True)
parser.add_argument('--width', type=int, required=True)
parser.add_argument('--core-config', type=Path, required=True)
parser.add_argument('--experiments', type=Path, required=True)
parser.add_argument('--toolchain', type=Path, required=True, help='folder holding resources/ (kernel and disk image)')
args = parser.parse_args()
spec = json.loads(args.core_config.read_text())
experiments = json.loads(args.experiments.read_text())
# Read the benchmark's files and shared libraries once before parsecmgmt runs, so code first
# executed inside the ROI comes from the page cache instead of the simulated IDE disk.
PRELOAD = '''bin=$(find pkgs -path "*/@WORKLOAD@/inst/*/bin/@WORKLOAD@" -type f | head -n 1)
find "$(dirname "$(dirname "$bin")")" -type f -exec cat {} + > /dev/null
for lib in $(ldd "$bin" | awk '/=>/ {print $3}'); do cat "$lib" > /dev/null; done
echo "__PRELOAD_DONE__:$bin"'''
sweeps = experiments['sweeps']
assert args.workload in experiments['workloads'], f'Workload not in experiments: {args.workload}'
assert args.cores in sweeps['cores']['values'] + [sweeps['width']['fixed_cores']], f'Core count not in experiments: {args.cores}'
assert args.width in sweeps['width']['values'] + [sweeps['cores']['fixed_width']], f'Width not in experiments: {args.width}'
assert spec['isa']['gem5'] == 'X86', 'The PARSEC disk image and kernel are x86'
started = time.monotonic()
root = args.toolchain
output = Path(m5.options.outdir)
events = []
boot = [SimpleCore(CPUTypes.ATOMIC, i, ISA.X86) for i in range(args.cores)]
detailed = [SimpleCore(CPUTypes.O3, i, ISA.X86) for i in range(args.cores)]
for core in detailed:
    configure_core(core.get_simobject(), spec, experiments, args.width)
processor = SwitchableProcessor({'boot': boot, 'detailed': detailed}, 'boot')
board = X86Board(
    clk_freq=spec['clock'], processor=processor,
    memory=getattr(gem5_memory, spec['memory']['gem5_class'])(size=spec['memory']['size']),
    cache_hierarchy=ConfiguredCacheHierarchy(spec))
board.clk_domain.voltage_domain.voltage = spec['voltage']
board.set_mem_mode(MemMode.ATOMIC)
board.set_kernel_disk_workload(
    kernel=KernelResource(local_path=str(root / 'resources/vmlinux-4.19.83')),
    disk_image=DiskImageResource(local_path=str(root / 'resources/parsec.img'),
                                root_partition='1'),
    kernel_args=board.get_default_kernel_args() + [
        'rw', 'init=/bin/bash', '--', '-c',
        '"echo __PARSEC_INIT_BEGIN__; /bin/mount -t proc proc /proc; '
        '/bin/mount -t sysfs sysfs /sys; /sbin/m5 readfile | /bin/bash; /sbin/m5 exit"'],
    readfile_contents=('''#!/bin/bash
export PATH=/sbin:/bin:/usr/sbin:/usr/bin:/usr/local/bin
echo __PARSEC_SCRIPT_BEGIN__
cd /home/gem5/parsec-benchmark || { m5 exit; exit 1; }
source env.sh
export OMP_NUM_THREADS=@CORES@
mkdir -p /tmp/parsec-run
@PRELOAD@
parsecmgmt -a run -p @WORKLOAD@ -c gcc-hooks -i simsmall -n @CORES@ -d /tmp/parsec-run > /tmp/parsec-run.log 2>&1
result=$?
cat /tmp/parsec-run.log
echo "__PARSEC_RUN_EXIT__:$result"
m5 writefile /tmp/parsec-run.log benchmark.log
echo "__PARSEC_LOG_EXPORT_EXIT__:$?"
if [ "$result" -eq 0 ]; then
    for name in prices.txt output.txt; do
        file=$(find /tmp/parsec-run -type f -name "$name" | head -n 1)
        if [ -n "$file" ]; then
            m5 writefile "$file" "$name"
            echo "__PARSEC_EXPORT_EXIT__:$name:$?"
        fi
    done
fi
m5 exit
'''.replace('@PRELOAD@', PRELOAD if experiments.get('page_cache_preload', False) else '')
   .replace('@CORES@',str(args.cores)).replace('@WORKLOAD@',args.workload)))


def record(name):
    event = {'event': name, 'elapsed_seconds': time.monotonic() - started,
             'sim_tick': int(m5.curTick())}
    events.append(event)
    (output / 'phases.json').write_text(json.dumps(events, indent=2) + '\n')
    print('PARSEC_PHASE ' + json.dumps(event), flush=True)


def require_previous_event(name):
    if not events or events[-1]['event'] != name:
        raise RuntimeError(f'Expected previous event {name}, got {events}')


def begin_roi():
    require_previous_event('initialization_begin')
    processor.switch_to_processor('detailed')
    m5.stats.reset()
    record('roi_begin')
    return False


def end_roi():
    require_previous_event('roi_begin')
    record('roi_end')
    m5.stats.dump()
    shutil.copyfile(output / 'stats.txt', output / 'roi-stats.txt')
    processor.switch_to_processor('boot')
    return False


def guest_exit():
    require_previous_event('roi_end')
    record('guest_exit')
    return True


simulator = Simulator(
    board=board,
    on_exit_event={ExitEvent.WORKBEGIN: begin_roi,
                   ExitEvent.WORKEND: end_roi, ExitEvent.EXIT: guest_exit})
record('initialization_begin')
simulator.run()
if [event['event'] for event in events] != [
        'initialization_begin', 'roi_begin', 'roi_end', 'guest_exit']:
    raise RuntimeError('PARSEC did not complete the expected ROI and guest exit')
