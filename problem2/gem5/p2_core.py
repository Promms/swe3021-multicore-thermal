"""Problem 2 O3 core (plan section 2).

Haswell values from configs/core_haswell.json, with WaFFLe's ROB 200 and an
8-wide pipeline. The registers (168/168) and the FU pool stay Haswell: on
x86 gem5 the architectural and microcode registers take 38 int and about
56 FP registers, so WaFFLe's 80/72 would leave almost nothing to rename.
"""
import json
from pathlib import Path

from m5.objects import FUDesc, FUPool, OpDesc

SPEC = json.loads((Path(__file__).resolve().parents[2] / 'configs/core_haswell.json').read_text())
WIDTHS = ('fetchWidth', 'decodeWidth', 'renameWidth', 'dispatchWidth',
          'issueWidth', 'wbWidth', 'commitWidth')


def configure_core(core):
    """Apply the P2 values to one BaseO3CPU."""
    for name, value in SPEC['o3'].items():
        setattr(core, name, value)
    core.numROBEntries = 200
    for name in WIDTHS:
        setattr(core, name, 8)
    core.instQueues[0].numEntries = SPEC['iq_entries']
    core.instQueues[0].fuPool = FUPool(FUList=[
        FUDesc(count=unit['count'],
               opList=[OpDesc(opClass=op, opLat=lat, pipelined=pipelined)
                       for op, lat, pipelined in unit['ops']])
        for unit in SPEC['fu_pool']])
    predictor = core.branchPred.conditionalBranchPred
    assert type(predictor).__name__ == SPEC['conditional_branch_predictor']['type']
    for name, value in SPEC['conditional_branch_predictor']['params'].items():
        setattr(predictor, name, value)
    core.mmu.itb.size = SPEC['itlb_entries']
    core.mmu.dtb.size = SPEC['dtlb_entries']
