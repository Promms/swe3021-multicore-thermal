"""Garnet 2D mesh with one router per tile and XY routing.

Tile t sits at (row, col) = divmod(t, cols), the same numbering as
problem2/gdp_policy.py Mesh. The caller says which router each controller
attaches to. Link latencies are wired like configs/topologies/Mesh_XY.py.
"""
from m5.objects import (
    GarnetExtLink,
    GarnetIntLink,
    GarnetNetwork,
    GarnetNetworkInterface,
    GarnetRouter,
)


class GarnetMesh(GarnetNetwork):
    def __init__(self, ruby_system, cols, rows, vnets,
                 router_latency=1, link_latency=1):
        super().__init__()
        self.ruby_system = ruby_system
        self.number_of_virtual_networks = vnets
        self.num_rows = rows
        self.routing_algorithm = 1   # XY (garnet/RoutingUnit.cc)
        self.ni_flit_size = 16       # [GDP] Table 2
        self.vcs_per_vnet = 4
        self.buffers_per_data_vc = 4
        self._cols, self._rows = cols, rows
        self._router_latency, self._link_latency = router_latency, link_latency

    def connect(self, placement):
        """placement: list of (controller, router id)."""
        n = self._cols * self._rows
        self.routers = [GarnetRouter(router_id=i, latency=self._router_latency)
                        for i in range(n)]
        self.ext_links = [
            GarnetExtLink(link_id=i, ext_node=c, int_node=self.routers[r],
                          latency=self._link_latency)
            for i, (c, r) in enumerate(placement)
        ]
        self.netifs = [GarnetNetworkInterface(id=i) for i in range(len(placement))]

        links = []

        def link(src, dst, out, inp, weight):
            links.append(GarnetIntLink(
                link_id=len(placement) + len(links),
                src_node=self.routers[src], dst_node=self.routers[dst],
                src_outport=out, dst_inport=inp,
                latency=self._link_latency, weight=weight))

        for row in range(self._rows):
            for col in range(self._cols):
                t = row * self._cols + col
                if col + 1 < self._cols:
                    link(t, t + 1, 'East', 'West', 1)
                    link(t + 1, t, 'West', 'East', 1)
                if row + 1 < self._rows:
                    link(t, t + self._cols, 'North', 'South', 2)
                    link(t + self._cols, t, 'South', 'North', 2)
        self.int_links = links
