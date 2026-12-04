"""MESI_Three_Level on a Garnet mesh: tile t holds core t's L1 and L2 and LLC bank t.

Based on the stdlib MESIThreeLevelCacheHierarchy. Changes:
- Garnet mesh (garnet_mesh.py) instead of SimplePt2Pt.
- The L1 (Ruby L0) talks to its L2 (Ruby L1) through the two buffers
  between them. It still gets an ext link because RubySystem requires one.
- Bank = address bits [6, 6 + log2(banks)), the stdlib default
  (l2_select_num_bits), so all ways of a set live in one bank.
- Directories go to the corner routers in turn, DMA to router 0, as in
  mesi_two_level_mesh.py.
"""
from m5.objects import (LRURP, BankPowerController, DerivedClockDomain, DMASequencer,
                        RubyPortProxy, RubySequencer, RubySystem)

from gem5.components.cachehierarchies.ruby.abstract_ruby_cache_hierarchy import (
    AbstractRubyCacheHierarchy,
)
from gem5.components.cachehierarchies.ruby.caches.mesi_three_level.directory import (
    Directory,
)
from gem5.components.cachehierarchies.ruby.caches.mesi_three_level.dma_controller import (
    DMAController,
)
from gem5.components.cachehierarchies.ruby.caches.mesi_three_level.l1_cache import L1Cache
from gem5.components.cachehierarchies.ruby.caches.mesi_three_level.l2_cache import L2Cache
from gem5.components.cachehierarchies.ruby.caches.mesi_three_level.l3_cache import L3Cache
from gem5.components.cachehierarchies.ruby.mesi_three_level_cache_hierarchy import (
    MESIThreeLevelCacheHierarchy,
)
from gem5.isas import ISA

from garnet_mesh import GarnetMesh


class MESIThreeLevelMesh(MESIThreeLevelCacheHierarchy):
    def __init__(self, l1i_size, l1i_assoc, l1d_size, l1d_assoc,
                 l2_size, l2_assoc, l3_size, l3_assoc, cols=4, rows=4,
                 router_latency=1, link_latency=1,
                 l1_to_l2_latency=6, l3_response_latency=2,
                 deadlock_threshold=None, lru=False):
        """Defaults are the team baseline (plan section 2).
        O3 pointer chase: L1 3, L2 11, LLC 31 + 4 per hop.

        l1_to_l2_latency: L1 (Ruby L0) request_latency and
        response_latency (stdlib 2). Both go into one ordered buffer to
        the L2, so they must stay equal.
        l3_response_latency: LLC bank (Ruby L2) l2_response_latency
        (stdlib 2).
        lru: the private L2 and the LLC banks replace by LRU ([WF] Table 1,
        WaFFLe runs). Without it they keep Ruby's default, TreePLRU, as in
        every GDP run; the stdlib sets LRU for the L1 caches either way."""
        super().__init__(l1i_size, l1i_assoc, l1d_size, l1d_assoc,
                         l2_size, l2_assoc, l3_size, l3_assoc,
                         num_l3_banks=cols * rows)
        self._cols, self._rows = cols, rows
        self._router_latency, self._link_latency = router_latency, link_latency
        # Ruby's deadlock watchdog in cycles; None keeps the gem5 default
        self._deadlock_threshold = deadlock_threshold
        self._l1_to_l2_latency = l1_to_l2_latency
        self._l3_response_latency = l3_response_latency
        self._lru = lru

    def incorporate_cache(self, board):
        AbstractRubyCacheHierarchy.incorporate_cache(self, board)
        tiles = self._cols * self._rows
        cores = board.get_processor().get_cores()
        assert len(cores) == tiles, f'{tiles} tiles need {tiles} cores, got {len(cores)}'
        line = board.get_cache_line_size()
        isa = board.processor.get_isa()

        self.ruby_system = RubySystem()
        self.ruby_system.number_of_virtual_networks = 3
        network = GarnetMesh(self.ruby_system, self._cols, self._rows, 3,
                             self._router_latency, self._link_latency)
        self.ruby_system.network = network

        self._l1_controllers = []
        self._l2_controllers = []
        for i, core in enumerate(cores):
            l1 = L1Cache(self._l1i_size, self._l1i_assoc, self._l1d_size,
                         self._l1d_assoc, network, core, line, isa,
                         board.get_clock_domain())
            l1.sequencer = RubySequencer(version=i, dcache=l1.Dcache,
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
                # The local APIC timer stays on the board clock (1/16). Its default
                # parent is the core's clock domain, which a per-core DVFS domain
                # (--gdvfs, --fg-dvfs) would slow down with the core. The APIC only
                # exists after connect_interrupt, so it cannot be set in p2_fs.py.
                for apic in core.get_simobject().interrupts:
                    apic.clk_domain = DerivedClockDomain(
                        clk_domain=board.get_clock_domain(), clk_divider=16)
            else:
                core.connect_interrupt()
            l1.request_latency = l1.response_latency = self._l1_to_l2_latency
            # MSHR 8 (WaFFLe). L1I and L1D share this one TBE table.
            l1.number_of_TBEs = 8
            self._l1_controllers.append(l1)

            l2 = L2Cache(self._l2_size, self._l2_assoc, network, core, tiles,
                         line, 0, isa, board.get_clock_domain())
            l2.ruby_system = self.ruby_system
            l2.bufferFromL0 = l1.bufferToL1
            l2.bufferToL0 = l1.bufferFromL1
            if self._lru:
                l2.cache.replacement_policy = LRURP()
            self._l2_controllers.append(l2)

        self._l3_controllers = [L3Cache(self._l3_size, self._l3_assoc, network,
                                        tiles, line, 0) for _ in range(tiles)]
        for l3 in self._l3_controllers:
            l3.ruby_system = self.ruby_system
            l3.l2_response_latency = self._l3_response_latency
            if self._lru:
                l3.L2cache.replacement_policy = LRURP()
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
                self._dma_controllers.append(DMAController(
                    DMASequencer(version=i, in_ports=port,
                                 ruby_system=self.ruby_system),
                    self.ruby_system))

        self.ruby_system.num_of_sequencers = len(self._l1_controllers) + len(
            self._dma_controllers)
        self.ruby_system.l1_controllers = self._l1_controllers
        self.ruby_system.l2_controllers = self._l2_controllers
        self.ruby_system.l3_controllers = self._l3_controllers
        self.ruby_system.directory_controllers = self._directory_controllers
        if self._dma_controllers:
            self.ruby_system.dma_controllers = self._dma_controllers

        corners = [0, self._cols - 1, tiles - self._cols, tiles - 1]
        # The L1 has no network buffers, but RubySystem needs every
        # controller on the network (configs/ruby/MESI_Three_Level.py does
        # the same), so it gets an ext link to its tile router.
        placement = (
            [(c, t) for t, c in enumerate(self._l1_controllers)]
            + [(c, t) for t, c in enumerate(self._l2_controllers)]
            + [(c, t) for t, c in enumerate(self._l3_controllers)]
            + [(d, corners[i % 4]) for i, d in enumerate(self._directory_controllers)]
            + [(c, 0) for c in self._dma_controllers]
        )
        network.connect(placement)

        self.ruby_system.sys_port_proxy = RubyPortProxy(ruby_system=self.ruby_system)
        board.connect_system_port(self.ruby_system.sys_port_proxy.in_ports)
