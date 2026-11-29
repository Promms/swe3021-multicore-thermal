"""One-core O3 installation check, not a PARSEC measurement configuration."""
import argparse

from gem5.components.boards.simple_board import SimpleBoard
from gem5.components.cachehierarchies.classic.private_l1_shared_l2_cache_hierarchy import PrivateL1SharedL2CacheHierarchy
from gem5.components.memory import SingleChannelDDR3_1600
from gem5.components.processors.cpu_types import CPUTypes
from gem5.components.processors.simple_processor import SimpleProcessor
from gem5.isas import ISA
from gem5.resources.resource import BinaryResource
from gem5.simulate.simulator import Simulator

parser = argparse.ArgumentParser()
parser.add_argument('--binary', required=True)
args = parser.parse_args()

processor = SimpleProcessor(cpu_type=CPUTypes.O3, isa=ISA.X86, num_cores=1)
for core in processor.get_cores():
    cpu = core.get_simobject()
    for name in ('fetchWidth', 'decodeWidth', 'renameWidth', 'dispatchWidth',
                 'issueWidth', 'wbWidth', 'commitWidth'):
        setattr(cpu, name, 4)

board = SimpleBoard(
    clk_freq='2GHz',
    processor=processor,
    memory=SingleChannelDDR3_1600(size='512MiB'),
    cache_hierarchy=PrivateL1SharedL2CacheHierarchy(
        l1d_size='32KiB', l1i_size='32KiB', l2_size='256KiB'),
)
board.set_se_binary_workload(BinaryResource(local_path=args.binary))
Simulator(board=board).run()

