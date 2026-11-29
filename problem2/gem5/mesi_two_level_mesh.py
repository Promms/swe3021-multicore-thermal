"""MESI_Two_Level on a Garnet mesh: tile t holds core t's L1 and LLC bank t.

Based on the stdlib MESITwoLevelCacheHierarchy. Changes:
- Garnet mesh (garnet_mesh.py) instead of SimplePt2Pt.
- L1 start_index_bit = 6. The stdlib L1 passes 64 (gem5/gem5#3618).
- Bank = address bits [6, 6 + log2(banks)), the stdlib default, so all ways
  of a set live in one bank. The LLC set index starts above those bits.
- Directories go to the corner routers in turn, DMA to router 0.
  Our decision; plan section 3 leaves memory controller placement open.
"""
import math

from m5.objects import (BankPowerController, DMASequencer, RubyPortProxy,
                        RubySequencer, RubySystem)

from gem5.components.cachehierarchies.ruby.abstract_ruby_cache_hierarchy import (
    AbstractRubyCacheHierarchy,
)
from gem5.components.cachehierarchies.ruby.caches.mesi_two_level.directory import Directory
from gem5.components.cachehierarchies.ruby.caches.mesi_two_level.dma_controller import (
    DMAController,
)
from gem5.components.cachehierarchies.ruby.caches.mesi_two_level.l1_cache import L1Cache
from gem5.components.cachehierarchies.ruby.caches.mesi_two_level.l2_cache import L2Cache
from gem5.components.cachehierarchies.ruby.mesi_two_level_cache_hierarchy import (
    MESITwoLevelCacheHierarchy,
)
from gem5.isas import ISA

from garnet_mesh import GarnetMesh


class MESITwoLevelMesh(MESITwoLevelCacheHierarchy):
    def __init__(self, l1i_size, l1i_assoc, l1d_size, l1d_assoc,
                 l2_size, l2_assoc, cols=4, rows=4,
                 router_latency=1, link_latency=1, deadlock_threshold=None):
        super().__init__(l1i_size, l1i_assoc, l1d_size, l1d_assoc,
                         l2_size, l2_assoc, num_l2_banks=cols * rows)
        self._cols, self._rows = cols, rows
        self._router_latency, self._link_latency = router_latency, link_latency
        # Ruby's deadlock watchdog in cycles; None keeps the gem5 default
        self._deadlock_threshold = deadlock_threshold

    def incorporate_cache(self, board):
        AbstractRubyCacheHierarchy.incorporate_cache(self, board)
        tiles = self._cols * self._rows
        cores = board.get_processor().get_cores()
        assert len(cores) == tiles, f'{tiles} tiles need {tiles} cores, got {len(cores)}'
        line = board.get_cache_line_size()

        self.ruby_system = RubySystem()
        self.ruby_system.number_of_virtual_networks = 3
        network = GarnetMesh(self.ruby_system, self._cols, self._rows, 3,
                             self._router_latency, self._link_latency)
        self.ruby_system.network = network

        self._l1_controllers = []
        for i, core in enumerate(cores):
            l1 = L1Cache(self._l1i_size, self._l1i_assoc, self._l1d_size,
                         self._l1d_assoc, network, core, tiles, line,
                         board.processor.get_isa(), board.get_clock_domain())
            l1.L1Icache.start_index_bit = int(math.log2(line))
            l1.L1Dcache.start_index_bit = int(math.log2(line))
            # MSHR 8 (WaFFLe). L1I and L1D share this one TBE table.
            l1.number_of_TBEs = 8
            l1.sequencer = RubySequencer(version=i, dcache=l1.L1Dcache,
                                         clk_domain=l1.clk_domain,
                                         ruby_system=self.ruby_system)
            if self._deadlock_threshold:
                l1.sequencer.deadlock_threshold = self._deadlock_threshold
            if board.has_io_bus():
                l1.sequencer.connectIOPorts(board.get_io_bus())
            l1.ruby_system = self.ruby_system
            core.connect_icache(l1.sequencer.in_ports)
            core.connect_dcache(l1.sequencer.in_ports)
            core.connect_walker_ports(l1.sequencer.in_ports, l1.sequencer.in_ports)
            if board.get_processor().get_isa() == ISA.X86:
                core.connect_interrupt(l1.sequencer.interrupt_out_port,
                                       l1.sequencer.in_ports)
            else:
                core.connect_interrupt()
            self._l1_controllers.append(l1)

        self._l2_controllers = [
            L2Cache(self._l2_size, self._l2_assoc, network, tiles, line)
            for _ in range(tiles)
        ]
        for l2 in self._l2_controllers:
            l2.ruby_system = self.ruby_system
        # Bank power gating (step 3). Does nothing until Python sends a command.
        self.ruby_system.bank_power = BankPowerController(num_banks=tiles)

        self._directory_controllers = [
            Directory(network, line, rng, port) for rng, port in board.get_mem_ports()
        ]
        for d in self._directory_controllers:
            d.ruby_system = self.ruby_system

        self._dma_controllers = []
        if board.has_dma_ports():
            for i, port in enumerate(board.get_dma_ports()):
                ctrl = DMAController(network, line)
                ctrl.dma_sequencer = DMASequencer(version=i, in_ports=port,
                                                  ruby_system=self.ruby_system)
                ctrl.ruby_system = self.ruby_system
                self._dma_controllers.append(ctrl)

        self.ruby_system.num_of_sequencers = len(self._l1_controllers) + len(
            self._dma_controllers)
        self.ruby_system.l1_controllers = self._l1_controllers
        self.ruby_system.l2_controllers = self._l2_controllers
        self.ruby_system.directory_controllers = self._directory_controllers
        if self._dma_controllers:
            self.ruby_system.dma_controllers = self._dma_controllers

        corners = [0, self._cols - 1, tiles - self._cols, tiles - 1]
        placement = (
            [(c, t) for t, c in enumerate(self._l1_controllers)]
            + [(c, t) for t, c in enumerate(self._l2_controllers)]
            + [(d, corners[i % 4]) for i, d in enumerate(self._directory_controllers)]
            + [(c, 0) for c in self._dma_controllers]
        )
        network.connect(placement)

        self.ruby_system.sys_port_proxy = RubyPortProxy(ruby_system=self.ruby_system)
        board.connect_system_port(self.ruby_system.sys_port_proxy.in_ports)
