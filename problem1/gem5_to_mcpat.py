"""Adapter A for gem5 v25.1 classic-cache x86 O3 PARSEC configurations."""
import copy
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n')


def read_stats(path):
    text = Path(path).read_text()
    require(text.count('Begin Simulation Statistics') == 1 and
            text.count('End Simulation Statistics') == 1, 'Expected one complete ROI stats block')
    result = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) < 2 or fields[0].startswith(('#', '-')):
            continue
        try:
            value = float(fields[1])
        except ValueError:
            continue
        require(fields[0] not in result, f'Duplicate stat: {fields[0]}')
        result[fields[0]] = value
    return result


class Mapping:
    def __init__(self, stats):
        self.stats = stats
        self.audit = {}

    def count(self, key):
        suppressed = ['.quiesceCycles', '.rename.intLookups', '.rename.fpLookups',
                      '.rename.intReturned', '.rename.fpReturned', '.rename.undoneMaps']
        if key not in self.stats and any(key.endswith(suffix) for suffix in suppressed):
            self.audit['zero_suppressed/' + key] = {
                'value':0, 'source':key, 'rule':'gem5 v25.1 o3/cpu.cc or rename.cc: self-prerequisite omits zero',
                'unit':'count'}
            return 0
        if key not in self.stats and key.endswith('::total'):
            # A 2-D vector with a single row (e.g. a bus with one requestor) prints no ::total line.
            rows = [k for k in self.stats if k.startswith(key[:-len('::total')] + '_') and not k.endswith('::total')]
            if len(rows) == 1:
                self.audit['single_row_total/' + key] = {
                    'value':self.stats[rows[0]], 'source':rows[0],
                    'rule':'gem5 prints no ::total for a single-row 2-D vector; total equals that row',
                    'unit':'count'}
                key = rows[0]
        require(key in self.stats, f'Missing required counter: {key}')
        value = self.stats[key]
        require(math.isfinite(value) and value >= 0, f'Invalid counter: {key}')
        return value

    def set(self, component, kind, name, value, source, rule='direct', unit='count'):
        if isinstance(value, (int, float)):
            require(math.isfinite(value) and value >= 0, f'Invalid XML field: {name}')
        node = component.find(f"{kind}[@name='{name}']")
        if node is None:
            node = ET.SubElement(component, kind, name=name)
        node.set('value', str(value))
        self.audit[f"{component.get('id')}/{kind}/{name}"] = {
            'value': value, 'source': source, 'rule': rule, 'unit': unit}

    def direct(self, component, name, key):
        self.set(component, 'stat', name, self.count(key), key)


def histogram(stats, prefix):
    values = {k[len(prefix):]: v for k, v in stats.items()
              if k.startswith(prefix) and k != prefix + 'total'}
    require(values and all(math.isfinite(v) and v >= 0 for v in values.values()),
            f'Invalid/missing histogram: {prefix}')
    require(sum(values.values()) == stats[prefix + 'total'], f'Histogram sum: {prefix}')
    return values


def fp_class(name):
    return name.startswith(('Float', 'Simd', 'Bf16'))


def cache_activity(mapping, component, cache):
    prefix = cache['path'] + '.'
    reads = {'ReadReq', 'ReadExReq', 'ReadSharedReq', 'ReadCleanReq',
             'LockedRMWReadReq', 'SoftPFReq', 'HardPFReq'}
    writes = {'WriteReq', 'LockedRMWWriteReq', 'WritebackDirty', 'WritebackClean',
              'WriteClean', 'UpgradeReq', 'SCUpgradeReq', 'StoreCondReq',
              'CleanEvict', 'CleanSharedReq', 'CleanInvalidReq'}
    sums = dict(read_accesses=0, write_accesses=0, read_misses=0, write_misses=0)
    evidence = []
    for key in mapping.stats:
        if not key.startswith(prefix) or not key.endswith('.accesses::total'):
            continue
        cmd = key[len(prefix):-len('.accesses::total')]
        require(cmd in reads | writes, f'Unmapped cache command: {key}')
        side = 'read' if cmd in reads else 'write'
        accesses = mapping.count(key)
        miss_key = prefix + cmd + '.misses::total'
        misses = mapping.count(miss_key) if miss_key in mapping.stats else 0
        require(misses <= accesses, f'Misses exceed accesses: {key}')
        sums[side + '_accesses'] += accesses
        sums[side + '_misses'] += misses
        evidence.append({'access_key': key, 'accesses': accesses, 'miss_key': miss_key,
                         'misses': misses, 'zero_suppressed': miss_key not in mapping.stats})
    require(evidence, f'No command activity: {prefix}')
    for name, value in sums.items():
        if component.find(f"stat[@name='{name}']") is not None:
            mapping.set(component, 'stat', name, value, evidence,
                        'Sum classified command counters; absent misses are gem5 CacheStats nozero')
    mapping.set(component, 'stat', 'conflicts', 0, 'model policy',
                'Not separately modeled; all observed misses retained')
    return sums


def buffer_sizes(cache, absent_prefetch_entries):
    # McPAT always builds a prefetch buffer; without a gem5 prefetcher use the model's minimum size.
    prefetcher = cache.get('prefetcher')
    entries = prefetcher['queue_size'] if prefetcher else absent_prefetch_entries
    return f"{cache['mshrs']},{cache['mshrs']},{entries},{cache['write_buffers']}"


def core_component(m, templates, system, core, i, cycles, clock, model, machine_bits, l1_caches,
                   allow_idle=False):
    """Append McPAT core i (O3 x86) to system. l1_caches(component) fills its L1s.
    allow_idle: a core that issued nothing gets zero activity instead of an error."""
    stats, mc_model = m.stats, model['mcpat']
    p = lambda c, n, v, s='model policy', r='explicit structural assumption', u='model parameter': m.set(c, 'param', n, v, s, r, u)
    s = lambda c, n, v, src='model policy', r='explicit approximation': m.set(c, 'stat', n, v, src, r)
    cp = core['path'] + '.'
    require(core['type'] == 'BaseO3CPU' and core['isa'][0]['type'] == 'X86ISA' and core['numThreads'] == 1,
            'Unsupported CPU/ISA/SMT')
    component = copy.deepcopy(templates['core0'])
    for node in component.iter('component'):
        node.set('id', node.get('id').replace('core0', f'core{i}'))
    component.set('name', f'core{i}')
    system.append(component)
    active = m.count(cp + 'numCycles')
    quiesce = m.count(cp + 'quiesceCycles')
    require(active + quiesce <= cycles, f'Core {i} recorded cycles exceed ROI')
    idle = cycles - active
    unaccounted = idle - quiesce
    iq = core['instQueues']
    require(len(iq) == 1 and iq[0]['numEntries'] % 2 == 0, 'Expected one even-sized unified IQ')
    fu = iq[0]['fuPool']['FUList']
    units = lambda test: sum(u['count'] for u in fu if any(test(o['opClass']) for o in u['opList']))
    direct_params = {'fetch_width': 'fetchWidth', 'decode_width': 'decodeWidth', 'issue_width': 'issueWidth',
                     'peak_issue_width': 'issueWidth', 'commit_width': 'commitWidth',
                     'number_hardware_threads': 'numThreads', 'instruction_buffer_size': 'fetchQueueSize',
                     'ROB_size': 'numROBEntries', 'phy_Regs_IRF_size': 'numPhysIntRegs',
                     'phy_Regs_FRF_size': 'numPhysFloatRegs', 'load_buffer_size': 'LQEntries',
                     'store_buffer_size': 'SQEntries'}
    for name, key in direct_params.items():
        p(component, name, core[key], cp + key, 'config value')
    for name, value in dict(clock_rate=clock, vdd=model['vdd'], x86=int(core['isa'][0]['type'] == 'X86ISA'),
                            machine_type=0,  # out-of-order (BaseO3CPU checked above)
                            opt_local=mc_model['opt_local'], fp_issue_width=core['issueWidth'],
                            pipeline_depth=model['pipeline_depth'], pipelines_per_core=mc_model['pipelines_per_core'],
                            decoded_stream_buffer_size=core['decodeWidth'],
                            instruction_window_size=iq[0]['numEntries']//2,
                            fp_instruction_window_size=iq[0]['numEntries']//2,
                            ALU_per_core=units(lambda op: op == 'IntAlu'),
                            MUL_per_core=units(lambda op: op == 'IntMult'),
                            # A McPAT FPU is a complete add/multiply/divide unit: count units that can multiply.
                            FPU_per_core=units(lambda op: op in {'FloatMult', 'SimdFloatMult'}),
                            # D-cache read/write ports = load units + store units that gem5 simulates.
                            memory_ports=units(lambda op: op in {'MemRead', 'MemWrite'}), LSU_order='ooo',
                            RAS_size=core['branchPred']['ras']['numEntries'],
                            number_of_BPT=mc_model['number_of_BPT'], number_of_BTB=mc_model['number_of_BTB']).items():
        p(component, name, value, 'config.json + power_thermal.json', 'See explicit model assumptions')
    committed = histogram(stats, cp + 'commitStats0.committedInstType::')
    issued = histogram(stats, cp + 'issuedInstType_0::')
    require(sum(committed.values()) == m.count(cp+'commitStats0.numOps'), 'Committed histogram/micro-op mismatch')
    total, fp_ops = sum(issued.values()), sum(v for k, v in issued.items() if fp_class(k))
    commit_fp = sum(v for k, v in committed.items() if fp_class(k))
    decoded = m.count(cp+'decode.decodedInsts')
    require(total > 0 or allow_idle, 'No issued micro-ops')
    m.direct(component, 'total_instructions', cp+'decode.decodedInsts')
    for name, value in [('int_instructions',decoded*(total-fp_ops)/total if total else 0),
                        ('fp_instructions',decoded*fp_ops/total if total else 0)]:
        s(component, name, value, [cp+'decode.decodedInsts', cp+'issuedInstType_0::*'],
          'Decoded micro-ops split by issued class proportions; front-end class mix approximation')
    for name, value in dict(committed_instructions=sum(committed.values()),
                            committed_int_instructions=sum(committed.values())-commit_fp,
                            committed_fp_instructions=commit_fp).items():
        s(component, name, value, cp + 'issuedInstType_0::* / commitStats0.committedInstType::*',
          'Disjoint committed micro-op classes; Float/Simd/Bf16 to FP, all remaining to integer')
    direct_stats = {'branch_instructions': 'branchPred.lookups_0::total',
                    'branch_mispredictions': 'branchPred.mispredicted_0::total',
                    'load_instructions': 'executeStats0.numLoadInsts', 'store_instructions': 'executeStats0.numStoreInsts',
                    'ROB_reads': 'rob.reads', 'ROB_writes': 'rob.writes',
                    'rename_reads': 'rename.intLookups', 'fp_rename_reads': 'rename.fpLookups',
                    'inst_window_reads': 'intInstQueueReads', 'inst_window_writes': 'intInstQueueWrites',
                    'inst_window_wakeup_accesses': 'intInstQueueWakeupAccesses',
                    'fp_inst_window_reads': 'fpInstQueueReads', 'fp_inst_window_writes': 'fpInstQueueWrites',
                    'fp_inst_window_wakeup_accesses': 'fpInstQueueWakeupAccesses',
                    'int_regfile_reads': 'executeStats0.numIntRegReads', 'int_regfile_writes': 'executeStats0.numIntRegWrites',
                    'float_regfile_reads': 'executeStats0.numFpRegReads', 'float_regfile_writes': 'executeStats0.numFpRegWrites',
                    'function_calls': 'commitStats0.functionCalls'}
    for name, key in direct_stats.items():
        m.direct(component, name, cp + key)
    for name, returned in [('rename_writes', 'intReturned'), ('fp_rename_writes', 'fpReturned')]:
        maps = m.count(cp + 'rename.committedMaps')
        require(maps > 0 or allow_idle, 'No committed register mappings')
        value = m.count(cp + 'rename.' + returned) * (maps + m.count(cp + 'rename.undoneMaps')) / maps if maps else 0
        s(component, name, value, [cp+'rename.'+returned, cp+'rename.committedMaps', cp+'rename.undoneMaps'],
          'Returned mappings scaled for speculative maps; approximation')
    alu = issued.get('IntAlu', 0)
    mul = issued.get('IntMult', 0) + issued.get('IntDiv', 0)
    fpu = sum(v for k, v in issued.items() if fp_class(k) and 'Mem' not in k)
    for name, value in [('ialu_accesses', alu), ('mul_accesses', mul), ('fpu_accesses', fpu),
                        ('cdb_alu_accesses', alu), ('cdb_mul_accesses', mul), ('cdb_fpu_accesses', fpu)]:
        s(component, name, value, cp+'issuedInstType_0::*', 'One activity/broadcast per issued op; SIMD uses generic FP model')
    s(component, 'total_cycles', cycles, ['simTicks', 'board.clk_domain.clock'], 'Full ROI cycles')
    s(component, 'busy_cycles', active, cp+'numCycles',
      'Recorded O3 numCycles, including idle cycles accounted on wakeCPU')
    s(component, 'idle_cycles', idle, ['simTicks', 'board.clk_domain.clock', cp+'numCycles', cp+'quiesceCycles'],
      'ROI cycles minus numCycles; quiesceCycles is a lower bound because activateContext accounts on wake; '
      'unaccounted residual is modeled as idle, not additional instruction activity')
    s(component, 'pipeline_duty_cycle', total/(cycles*core['issueWidth']),
      [cp+'issuedInstType_0::total', 'simTicks', 'board.clk_domain.clock', cp+'issueWidth'],
      'Issued micro-ops / ROI cycles / issue width')
    require(0 <= total/(cycles*core['issueWidth']) <= 1, 'Invalid pipeline utilization')
    s(component, 'context_switches', 0, 'model policy', 'No register-window model; not a measured OS switch count')
    for field in component.findall('stat'):
        if field.get('name').endswith('_duty_cycle') and field.get('name') != 'pipeline_duty_cycle':
            s(component, field.get('name'), mc_model['unit_duty_cycle'], 'fixed unit-duty model assumption',
              'Not measured; IFU/LSU/ALU duty also scales runtime pipeline energy in McPAT core.cc')
    s(component, 'BR_duty_cycle', mc_model['unit_duty_cycle'], 'peak model policy', 'Explicit peak branch activity')
    bp = core['branchPred']['conditionalBranchPred']
    require(bp['type'] == 'TournamentBP', 'Unsupported predictor')
    pred = component.find("component[@name='PBT']")
    for name, value in dict(local_predictor_size=f"{int(math.log2(bp['localPredictorSize']))},{bp['localCtrBits']}",
                            local_predictor_entries=bp['localHistoryTableSize'],
                            global_predictor_entries=bp['globalPredictorSize'], global_predictor_bits=bp['globalCtrBits'],
                            chooser_predictor_entries=bp['choicePredictorSize'], chooser_predictor_bits=bp['choiceCtrBits']).items():
        p(pred, name, value, cp+'branchPred.conditionalBranchPred', 'Tournament predictor table mapping')
    for label, key in [('itlb', 'itb'), ('dtlb', 'dtb')]:
        tlb = component.find(f"component[@name='{label}']")
        p(tlb, 'number_entries', core['mmu'][key]['size'], cp+'mmu.'+key+'.size', 'config value')
        for field, suffix in [('total_accesses', 'Accesses'), ('total_misses', 'Misses')]:
            keys = [cp+f'mmu.{key}.{kind}{suffix}' for kind in ['rd', 'wr', 'ex']]
            s(tlb, field, sum(m.count(k) for k in keys), keys, 'Sum read/write/execute translations')
        s(tlb, 'conflicts', 0, 'model policy', 'Misses retained; no extra conflict category')
    l1_caches(component)
    btb = component.find("component[@name='BTB']")
    target_bytes = machine_bits // 8
    p(btb, 'BTB_config', f"{core['branchPred']['btb']['numEntries']*target_bytes},{target_bytes},"
      f"{core['branchPred']['btb']['associativity']},{mc_model['cache_banks']},{mc_model['cache_throughput']},1",
      cp+'branchPred.btb', 'One machine-word target per entry; one-cycle timing assumption')
    m.direct(btb, 'read_accesses', cp+'branchPred.BTBLookups')
    m.direct(btb, 'write_accesses', cp+'branchPred.BTBUpdates')
    return {'id':f'core{i}', 'active_cycles':active, 'quiesce_cycles':quiesce,
            'idle_cycles':idle, 'unaccounted_cycles_modeled_idle':unaccounted,
            'isa_instructions':m.count(cp+'commitStats0.numInsts'),
            'committed_micro_ops':sum(committed.values()), 'issued_micro_ops':total}


def memory_controller(m, templates, system, controllers, freq, model, block_size, address_bits):
    """Append the McPAT memory controller for gem5 DRAM controllers (one per channel)."""
    mc_model = model['mcpat']
    p = lambda c, n, v, s='model policy', r='explicit structural assumption', u='model parameter': m.set(c, 'param', n, v, s, r, u)
    s = lambda c, n, v, src='model policy', r='explicit approximation': m.set(c, 'stat', n, v, src, r)
    mc = copy.deepcopy(templates['mc']); system.append(mc)
    dram = controllers[0]['dram']
    ddr_mhz = round(freq/dram['tCK']/1e6)
    databus_bits = dram['devices_per_rank']*dram['device_bus_width']
    for name, value in dict(mc_clock=ddr_mhz, vdd=model['vdd'], peak_transfer_rate=2*ddr_mhz*databus_bits//8,
                            block_size=block_size,
                            number_mcs=len(controllers),
                            memory_channels_per_mc=1,  # gem5 creates one controller per channel
                            number_ranks=dram['ranks_per_channel'],
                            req_window_size_per_channel=dram['read_buffer_size'],
                            IO_buffer_size_per_channel=dram['write_buffer_size'],
                            databus_width=databus_bits, addressbus_width=address_bits,
                            **mc_model['mc']).items():
        p(mc, name, value, 'board.memory.mem_ctrl + model policy', 'Generic DDR controller/PHY surrogate')
    for field, key in [('memory_reads','readReqs'),('memory_writes','writeReqs')]:
        keys = [c['path']+'.'+key for c in controllers]
        s(mc, field, sum(m.count(k) for k in keys), keys, 'Sum controller requests; no off-chip DRAM power')
    s(mc, 'memory_accesses', sum(m.count(c['path']+'.'+k) for c in controllers for k in ['readReqs','writeReqs']),
      'board.memory.mem_ctrl*.readReqs/writeReqs', 'Reads + writes')


def finish_template(m, templates, system, template_path):
    """Add the disabled placeholders McPAT needs and audit inherited template fields."""
    p = lambda c, n, v, s='model policy', r='explicit structural assumption', u='model parameter': m.set(c, 'param', n, v, s, r, u)
    s = lambda c, n, v, src='model policy', r='explicit approximation': m.set(c, 'stat', n, v, src, r)
    # McPAT's positional parser requires these placeholders even when disabled.
    for name, count_field in [('niu','number_units'),('pcie','number_units'),('flashc','number_flashcs')]:
        disabled = copy.deepcopy(templates[name]); system.append(disabled)
        p(disabled, count_field, 0, 'model scope', 'Peripheral excluded from CPU die model')
        for field in disabled.findall('stat'):
            s(disabled, field.get('name'), 0, 'disabled component', 'Zero instances, no activity')
    for component in system.iter('component'):
        for field in component:
            if field.tag not in {'stat','param'}:
                continue
            key = f"{component.get('id')}/{field.tag}/{field.get('name')}"
            require(field.tag != 'stat' or key in m.audit, f'Unmapped example statistic: {key}')
            if key not in m.audit:
                m.audit[key] = {'value':field.get('value'), 'source':str(template_path),
                                'rule':'Inherited structural template assumption; not measured', 'unit':'model parameter'}


def convert(pilot, model_path, template_path, output, core_config_path=None, temperature=None):
    pilot, output = Path(pilot), Path(output)
    cfg = json.loads((pilot / 'gem5/config.json').read_text())
    # Cache layout and ISA widths come from the core config the run was built from.
    spec = json.loads(Path(core_config_path or pilot / 'core_config.json').read_text())
    meta = json.loads((pilot / 'metadata.json').read_text())
    summary = json.loads((pilot / 'summary.json').read_text())
    phases = json.loads((pilot / 'gem5/phases.json').read_text())
    model = json.loads(Path(model_path).read_text())
    mc_model = model['mcpat']
    require(summary['completed'] and summary['process_returncode'] == 0, 'Pilot did not complete')
    stats = read_stats(pilot / 'gem5/roi-stats.txt')
    m = Mapping(stats)
    ticks, freq = m.count('simTicks'), m.count('simFreq')
    require(ticks > 0 and freq > 0, 'ROI time must be positive')
    event_ticks = {p['event']: p['sim_tick'] for p in phases}
    require(event_ticks['roi_end'] - event_ticks['roi_begin'] == ticks and
            event_ticks['roi_end'] == m.count('finalTick'), 'Stats do not match ROI events')
    board = cfg['board']
    cores = [c['core'] for c in board['processor']['detailed']]
    require(len(cores) == meta['simulated_cores'], 'Core count metadata/config mismatch')
    # Runs before the width policy was recorded varied all seven O3 widths together.
    varied = meta.get('width_parameters', ['fetchWidth','decodeWidth','renameWidth','dispatchWidth',
                                           'issueWidth','wbWidth','commitWidth'])
    fixed = meta.get('fixed_widths', {})
    require(not set(varied) & set(fixed), 'A width cannot be both varied and fixed')
    require(all(c[k] == meta['pipeline_width'] for c in cores for k in varied),
            'Pipeline width metadata/config mismatch')
    require(all(c[k] == v for c in cores for k, v in fixed.items()), 'Fixed pipeline widths changed')
    period = board['clk_domain']['clock'][0]
    cycles, clock = ticks / period, round(freq / period / 1e6)
    require(board['clk_domain']['voltage_domain']['voltage'] == [model['vdd']], 'Vdd mismatch')
    require(all(c['clk_domain'] == board['clk_domain']['path'] for c in cores), 'Mixed core clocks')
    require(sum(m.count(c['path'] + '.commitStats0.numInsts') for c in cores) == m.count('simInsts'), 'ISA instruction sum')
    require(sum(m.count(c['path'] + '.commitStats0.numOps') for c in cores) == m.count('simOps'), 'Micro-op sum')
    tree = ET.parse(template_path)
    system = tree.getroot().find('component')
    templates = {c.get('name'): copy.deepcopy(c) for c in system.findall('component')}
    for c in system.findall('component'):
        system.remove(c)
    p = lambda c, n, v, s='model policy', r='explicit structural assumption', u='model parameter': m.set(c, 'param', n, v, s, r, u)
    s = lambda c, n, v, src='model policy', r='explicit approximation': m.set(c, 'stat', n, v, src, r)
    cache_h = board['cache_hierarchy']
    levels = spec['caches']['levels']
    private = [lv for lv in levels if lv['scope'] == 'private']
    shared = [lv for lv in levels if lv['scope'] == 'shared']
    require(len(private) <= 1 and 1 <= len(shared) <= 2, 'McPAT models at most one private and two shared levels')
    # McPAT has an L2 slot (private or shared) and an L3 slot (shared).
    l2_caches = cache_h[private[0]['gem5_name']] if private else [cache_h[shared[0]['gem5_name']]]
    l3_caches = [cache_h[lv['gem5_name']] for lv in (shared if private else shared[1:])]
    require(len(l3_caches) <= 1, 'McPAT has one L3 slot')
    require(not private or len(l2_caches) == len(cores), 'Private L2 count must equal core count')
    noc_buses = [lv['bus'] for lv in shared] + [spec['membus']]
    system_params = dict(number_of_cores=len(cores), number_of_L1Directories=0, number_of_L2Directories=0,
                         number_of_L2s=len(l2_caches), Private_L2=int(bool(private)),
                         number_of_L3s=len(l3_caches), number_of_NoCs=len(noc_buses),
                         homogeneous_cores=0, homogeneous_NoCs=0, homogeneous_L1Directories=0,
                         homogeneous_L2Directories=0, homogeneous_L2s=0, homogeneous_L3s=0,
                         number_cache_levels=1 + len(levels),
                         core_tech_node=model['technology_nm'], target_core_clockrate=clock,
                         temperature=model['leakage_reference_kelvin'] if temperature is None else temperature,
                         interconnect_projection_type=mc_model['interconnect_projection_type'],
                         device_type=mc_model['device_type'], longer_channel_device=mc_model['longer_channel_device'],
                         power_gating=mc_model['power_gating'], machine_bits=spec['isa']['machine_bits'],
                         virtual_address_width=spec['isa']['virtual_address_width'],
                         physical_address_width=spec['isa']['physical_address_width'])
    for name, value in system_params.items():
        p(system, name, value, 'config.json + power_thermal.json', 'Explicit modeled topology/technology')
    s(system, 'total_cycles', cycles, ['simTicks', 'simFreq', 'board.clk_domain.clock'], 'simTicks / clock ticks')
    s(system, 'idle_cycles', 0, 'system envelope', 'Per-core idle retained separately; system spans full ROI')
    s(system, 'busy_cycles', cycles, 'system envelope', 'Full ROI')
    normalized = {'roi_seconds': ticks / freq, 'roi_ticks': ticks, 'sim_freq': freq,
                  'cycles': cycles, 'clock_mhz_exact': freq / period / 1e6,
                  'clock_mhz_mcpat': clock, 'mcpat_seconds': cycles / (clock * 1e6),
                  'isa_instructions': stats['simInsts'], 'micro_ops': stats['simOps'], 'cores': []}
    normalized['time_error_ppm'] = (normalized['mcpat_seconds'] / normalized['roi_seconds'] - 1) * 1e6
    # McPAT takes an integer MHz clock, so rounding can shift time by at most 0.5 MHz / clock.
    require(abs(normalized['time_error_ppm']) <= 0.5e6 / clock + 1e-6, 'Clock quantization exceeds integer-MHz bound')
    for i, core in enumerate(cores):
        def l1_caches(component, i=i):
            for label, cache in [('icache', cache_h[spec['caches']['l1i']['gem5_name']][i]),
                                 ('dcache', cache_h[spec['caches']['l1d']['gem5_name']][i])]:
                target = component.find(f"component[@name='{label}']")
                values = [cache['size'], cache['tags']['block_size'], cache['assoc'],
                          mc_model['cache_banks'], mc_model['cache_throughput'],
                          max(cache['tag_latency'], cache['data_latency']), cache['tags']['block_size']*8,
                          int(not cache['is_read_only'])]
                p(target, label+'_config', ','.join(map(str, values)), cache['path'],
                  'Config size/line/ways/latency; one modeled bank, one-cycle throughput; output bits=line bits')
                p(target, 'buffer_sizes', buffer_sizes(cache, mc_model['absent_prefetch_buffer_entries']), cache['path'], 'Fill-buffer capacity approximated by MSHRs')
                cache_activity(m, target, cache)
        normalized['cores'].append(core_component(m, templates, system, core, i, cycles, clock,
                                                  model, spec['isa']['machine_bits'], l1_caches))
    def shared_cache(component, slot, cache, extra_fields):
        fields = [cache['size'], cache['tags']['block_size'], cache['assoc'], mc_model['cache_banks'],
                  mc_model['cache_throughput'], max(cache['tag_latency'], cache['data_latency'])] + extra_fields
        p(component, slot, ','.join(map(str, fields)), cache['path'], 'Config size/line/ways/latency; modeled banks and throughput')
        p(component, 'buffer_sizes', buffer_sizes(cache, mc_model['absent_prefetch_buffer_entries']), cache['path'], 'Fill-buffer capacity approximated by MSHRs')
        for name, value in dict(clockrate=clock, vdd=model['vdd'], ports=mc_model['cache_ports'],
                                device_type=mc_model['device_type']).items():
            p(component, name, value)
        cache_activity(m, component, cache)
        s(component, 'duty_cycle', mc_model['unit_duty_cycle'], 'peak model policy', 'Peak only')

    for i, cache in enumerate(l2_caches):
        l2 = copy.deepcopy(templates['L20']); l2.set('id', f'system.L2{i}'); l2.set('name', f'L2{i}'); system.append(l2)
        shared_cache(l2, 'L2_config', cache, [cache['tags']['block_size']*8, 1])
    for i, cache in enumerate(l3_caches):
        l3 = copy.deepcopy(templates['L30']); l3.set('id', f'system.L3{i}'); l3.set('name', f'L3{i}'); system.append(l3)
        shared_cache(l3, 'L3_config', cache, [1])
    for i, key in enumerate(noc_buses):
        bus = cache_h[key]
        noc = copy.deepcopy(templates['noc0']); noc.set('id',f'system.NoC{i}'); noc.set('name',f'noc{i}'); system.append(noc)
        for name, value in dict(clockrate=clock, vdd=model['vdd'], flit_bits=bus['width']*8, **mc_model['noc']).items():
            p(noc, name, value, bus['path']+' + model policy', 'Shared bus surrogate; area assigned to uncore')
        keys = [bus['path']+'.pktCount::total', bus['path']+'.pktSize::total']
        s(noc, 'total_accesses', m.count(keys[0])+m.count(keys[1])/bus['width'], keys,
          'Header beat per packet + payload bytes / bus width; approximate transfer count')
        s(noc, 'duty_cycle', mc_model['unit_duty_cycle'], 'peak model policy', 'Peak only')
    memory_controller(m, templates, system, board['memory']['mem_ctrl'], freq, model,
                      cache_h[spec['caches']['l1d']['gem5_name']][0]['tags']['block_size'],
                      spec['isa']['physical_address_width'])
    finish_template(m, templates, system, template_path)
    ET.indent(tree, space='  ')
    tree.write(output/'mcpat.xml', encoding='utf-8', xml_declaration=True)
    write_json(output/'normalized-roi.json', normalized)
    write_json(output/'mapping-audit.json', m.audit)
    return normalized
