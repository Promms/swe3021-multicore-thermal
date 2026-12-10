"""Power counters every trace interval (plan step 2, D1; 0.1M cycles).

A full stats dump is about 2.5 MB, so dumping every 0.1M cycles would write
about 5 GB per 200M-cycle run. Instead a Python stats visitor writes only the
counters that problem2/p2_mcpat.py and the policy read, in stats.txt's text
format (Begin/End blocks, "name value" lines), to a gzip file. Names follow
gem5's Text output (src/base/stats/text.cc) for scalars, vectors and 2-D
vectors; --trace-check also writes the normal stats.txt dump at the same
ticks so the two can be compared.
"""
import gzip
import re

from m5.objects import Root
from m5.stats.gem5stats import JsonOutputVistor
import _m5.stats as _stats

TOTAL, NOZERO = 0x0010, 0x0100
# Core counters problem1.gem5_to_mcpat.core_component reads (and the policy's IPC).
CORE_KEEP = re.compile(
    r'(numCycles|quiesceCycles|decode\.decodedInsts'
    r'|commitStats0\.(numInsts|numOps|functionCalls|committedInstType::.*)'
    r'|issuedInstType_0::.*'
    r'|branchPred\.(lookups_0::total|mispredicted_0::total|BTBLookups|BTBUpdates)'
    r'|executeStats0\.(numLoadInsts|numMemRefs|num(Int|Fp)Reg(Reads|Writes))'
    r'|rob\.(reads|writes)'
    r'|rename\.(intLookups|fpLookups|intReturned|fpReturned|committedMaps|undoneMaps)'
    r'|(int|fp)InstQueue(Reads|Writes|WakeupAccesses)'
    r'|mmu\.(itb|dtb)\.(rd|wr|ex)(Accesses|Misses))$')
CACHE_KEEP = re.compile(r'(m_demand_misses|m_demand_hits'
                        r'|numDataArrayReads|numDataArrayWrites)$')
# --c6: time per core power state (OFF = power gated)
GATE_KEEP = re.compile(CORE_KEEP.pattern + r'|^power_state[.](pwrStateResidencyTicks::.*|numTransitions)$')
MEM_KEEP = re.compile(r'(readReqs|writeReqs)$')


def lines(info, name):
    """(name, value) pairs as gem5's Text output names them."""
    flags = info.flags
    if isinstance(info, _stats.Vector2dInfo):
        x, y = info.x_size, info.y_size
        xs = list(info.subnames) if any(info.subnames) else []
        ys = list(info.ysubnames) if any(info.ysubnames) else []
        vals = list(info.value)
        for i in range(x):
            if xs and (i >= len(xs) or not xs[i]):
                continue
            row = vals[i * y:(i + 1) * y]
            yield from vector(f"{name}_{xs[i] if xs else i}", row, ys, flags, force=True)
        if flags & TOTAL and x > 1:
            yield f'{name}::total', sum(vals)
    elif isinstance(info, _stats.VectorInfo):
        subs = list(info.subnames) if any(info.subnames) else []
        yield from vector(name, list(info.value), subs, flags, force=False)
    elif isinstance(info, _stats.ScalarInfo):
        yield name, info.value


def vector(name, vec, subs, flags, force):
    if len(vec) == 1:
        yield (f"{name}::{subs[0] if subs else 0}" if force else name), vec[0]
        return
    if not (flags & NOZERO) or sum(vec) != 0:
        for i, v in enumerate(vec):
            if subs and (i >= len(subs) or not subs[i]):
                continue
            yield f"{name}::{subs[i] if subs else i}", v
    if flags & TOTAL:
        yield f'{name}::total', sum(vec)


def stat_path(path):
    """SimObject paths pad list indices (cores00); stats.txt does not (cores0).
    Legacy stats (the routers) keep the padded name."""
    return re.sub(r'(?<=[a-z_])0+(?=\d)', '', path)


def walk(group, prefix, keep, out, base=None):
    """Stats of group and its subgroups; keep matches the name below base."""
    base = prefix if base is None else base
    for info in group.getStats():
        for n, v in lines(info, prefix + info.name):
            if keep.search(n[len(base):]):
                out[n] = v
    for sub, g in group.getStatGroups().items():
        walk(g, prefix + sub + '.', keep, out, base)


class PowerTrace(JsonOutputVistor):
    """Stats visitor: m5.stats.dump() calls dump() after preparing the stats."""

    def __init__(self, path, cores, caches, mem_ctrls, routers, gate=False):
        super().__init__(str(path))
        self.cores, self.caches, self.mem_ctrls = cores, caches, mem_ctrls
        self.routers = routers
        self.core_keep = GATE_KEEP if gate else CORE_KEEP
        self.out = gzip.open(path, 'wt', compresslevel=6)
        self.records = []        # kept in memory only for the policy (see p2_fs.py)

    def collect(self):
        values = {}
        for info in Root.getInstance().getStats():      # root stats only, no subtree
            if info.name in ('simTicks', 'simFreq'):
                values[info.name] = info.value
        for core in self.cores:
            pre = stat_path(core.path()) + '.executeStats0.'
            walk(core, stat_path(core.path()) + '.', self.core_keep, values)
            # A Formula in gem5 (base.cc: numMemRefs - numLoadInsts); Python
            # cannot read formulas, so it is computed here the same way.
            values[pre + 'numStoreInsts'] = values[pre + 'numMemRefs'] - values[pre + 'numLoadInsts']
        for cache in self.caches:
            pre = stat_path(cache.path()) + '.'
            walk(cache, pre, CACHE_KEEP, values)
            # Formula in CacheMemory.cc: m_demand_hits + m_demand_misses.
            values[pre + 'm_demand_accesses'] = values[pre + 'm_demand_hits'] + values[pre + 'm_demand_misses']
        for mc in self.mem_ctrls:
            walk(mc, stat_path(mc.path()) + '.', MEM_KEEP, values)
        # Garnet router counters are legacy stats that Python cannot read, so
        # the step 2 gem5 patch exports Router::crossbarActivity(). The name
        # matches the legacy stat in stats.txt.
        for r in self.routers:
            values[r.path() + '.crossbar_activity'] = r.getCCObject().crossbarActivity()
        return values

    def dump(self, roots=None):
        values = self.collect()
        self.out.write('\n---------- Begin Simulation Statistics ----------\n')
        self.out.write(''.join(f'{k} {v!r}\n' for k, v in values.items()))
        self.out.write('\n---------- End Simulation Statistics   ----------\n')
        self.records.append(values)

    def close(self):
        self.out.close()
