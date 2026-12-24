"""Read a KiCad XML netlist and optionally a board. Enforce structural,
functional-role parity, tiered EE placement-distance, bypass-ordering,
.kicad_pro DRC rule-integrity, silkscreen traceability, and 4+ layer
critical-net reference-plane gates."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from pathlib import Path
import xml.etree.ElementTree as ET

FIELDS = 'Function Block Anchor LocalPad Priority PlaceRule ConstraintID Evidence'.split()
OPTIONAL_FIELDS = ('RoutingRole', 'MaxDist_mm', 'PlacementWaiver')
LEVELS = ('critical', 'high', 'normal', 'low')

GND_NET_NAMES = {'GND', 'AGND', 'DGND', 'PGND', 'VSS', 'GNDA', 'GNDD', 'GND_ISO'}

# DRC severities in sibling .kicad_pro that must never be silenced to "ignore"
NEVER_IGNORE_DRC_RULES = (
    'annular_width',
    'clearance',
    'copper_edge_clearance',
    'courtyards_overlap',
    'hole_clearance',
    'invalid_outline',
    'shorting_items',
    'silk_edge_clearance',
    'silk_over_copper',
    'silk_overlap',
    'track_dangling',
    'tracks_crossing',
    'unconnected_items',
    'via_dangling',
)

# Built-in tiered pad-center distance defaults (mm) for physics-critical RoutingRoles
# when neither MaxDist_mm nor an explicit numeric <X mm in PlaceRule applies.
# Tuple: (target_ref_prefixes, critical_limit_mm, default_limit_mm)
ROLE_DEFAULTS = {
    'CAP_HF_BYPASS': (('U',), 4.5, 7.5),
    'CAP_REG_INPUT': (('U', 'L', 'Q'), 6.0, 6.0),
    'CAP_BUCK_INPUT': (('U', 'L', 'Q'), 6.0, 6.0),
    'CAP_BOOST_INPUT': (('U', 'L', 'Q'), 6.0, 6.0),
    'CAP_ADC_RESERVOIR': (('U',), 6.0, 6.0),
    'CAP_RESET_DELAY': (('U',), 6.0, 6.0),
    'ESD_CLAMP': (('J',), 10.0, 10.0),
    'XTAL': (('U',), 8.0, 8.0),
    'XTAL_LOAD_CAP': (('U',), 8.0, 8.0),
    'RES_FB_DIVIDER': (('U',), 8.0, 8.0),
    'RES_SENSE_KELVIN': (('U', 'Q', 'L'), 8.0, 8.0),
}

CRITICAL_NET_PATTERNS = (
    re.compile(r'(?:^|/)(?:USB_?D[PM+-]|USB_?D(?:PLUS|MINUS)|D\+|D-)$', re.I),
    re.compile(r'(?:^|/)(?:ETH_(?:TX|RX)[PN+-]?|CAN_[HL]|RS485_[AB])$', re.I),
    re.compile(r'(?:^|/)Net-\([^)]*-SW\d*\)$', re.I),
    re.compile(r'(?:^|/).*(?:BUCK|BOOST|DCDC|CONV|EPD)_SW[HC0-9]*$', re.I),
    re.compile(r'(?:^|/).*_SW_NODE\d*$', re.I),
)


def parse_capacitance_nf(value: str) -> float | None:
    """Parse MLCC values such as '100nF 16V', '0.1uF', or '22uF' into nF."""
    m = re.search(r'(\d+(?:\.\d+)?)\s*(p|n|u|µ|m)f?\b', value or '', re.I)
    if not m:
        return None
    scale = {'p': 1e-3, 'n': 1.0, 'u': 1e3, 'µ': 1e3, 'm': 1e6}
    return float(m.group(1)) * scale[m.group(2).lower()]


def parse_rule_mm(place_rule: str) -> tuple[float | None, set[str]]:
    """Extract numeric `<X mm` / `<= X mm` limit and mentioned pin numbers from PlaceRule."""
    m = re.search(r'<=?\s*(\d+(?:\.\d+)?)\s*mm\b', place_rule or '', re.I)
    if not m:
        return None, set()
    pins = set(re.findall(r'\bpin\s+(\d+)\b', place_rule or '', re.I))
    return float(m.group(1)), pins


def is_gnd_net(net_name: str) -> bool:
    base = (net_name or '').strip().lstrip('/').upper()
    return base in GND_NET_NAMES or base.startswith('GND')


def is_critical_net(net_name: str, extra_nets: set[str] | None = None) -> bool:
    if extra_nets and net_name in extra_nets:
        return True
    return any(pat.search(net_name or '') for pat in CRITICAL_NET_PATTERNS)


def load_waivers(waiver_path: Path | None) -> dict[str, str]:
    if not waiver_path:
        return {}
    raw = json.loads(waiver_path.read_text(encoding='utf-8-sig'))
    out: dict[str, str] = {}
    if isinstance(raw, dict) and isinstance(raw.get('waivers'), list):
        for entry in raw['waivers']:
            key = str(entry.get('key', '')).strip()
            reason = str(entry.get('reason', '')).strip()
            if key:
                out[key] = reason or 'waived'
    elif isinstance(raw, dict):
        for key, reason in raw.items():
            out[str(key).strip()] = str(reason).strip() or 'waived'
    return out


def load_routing_roles_csv(csv_path: Path) -> dict[str, str]:
    roles: dict[str, str] = {}
    with csv_path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or len(reader.fieldnames) < 2:
            raise ValueError(f'Invalid routing-roles CSV header: {csv_path}')
        ref_col = next(
            (c for c in reader.fieldnames if c.strip().lower() in ('ref', 'reference', 'designator')),
            reader.fieldnames[0],
        )
        role_col = next(
            (c for c in reader.fieldnames if c.strip().lower() in ('routingrole', 'routing_role', 'role')),
            reader.fieldnames[1],
        )
        for row in reader:
            ref = (row.get(ref_col) or '').strip()
            role = (row.get(role_col) or '').strip()
            if ref:
                roles[ref] = role
    return roles


def check_routing_role_parity(parts: dict[str, dict], csv_roles: dict[str, str]) -> list[str]:
    errors: list[str] = []
    xml_roles = {ref: p['RoutingRole'] for ref, p in parts.items() if p.get('RoutingRole')}
    for ref, role in sorted(xml_roles.items()):
        if ref not in csv_roles:
            errors.append(f'{ref} has RoutingRole={role} in XML but is missing from routing-roles CSV')
        elif csv_roles[ref] != role:
            errors.append(f'{ref} RoutingRole mismatch: XML={role} vs CSV={csv_roles[ref]}')
    for ref, role in sorted(csv_roles.items()):
        if ref not in xml_roles:
            errors.append(f'{ref} ({role}) in routing-roles CSV is missing from XML')
    return errors


def audit_project_rules(board_path: Path) -> list[str]:
    """Return any critical DRC rules silenced to 'ignore' in sibling .kicad_pro."""
    pro_path = board_path.with_suffix('.kicad_pro')
    if not pro_path.is_file():
        return []
    pro_data = json.loads(pro_path.read_text(encoding='utf-8-sig'))
    sevs = pro_data.get('board', {}).get('design_settings', {}).get('rule_severities', {})
    return sorted(r for r in NEVER_IGNORE_DRC_RULES if str(sevs.get(r, '')).lower() == 'ignore')


def evaluate_distance_rule(
    part: dict,
    anchor_index: int,
    anchor_count: int,
    target: str,
    dist_mm: float,
    net_name: str,
    is_wide_connector: bool,
) -> tuple[float | None, str, str]:
    """Return (limit_mm, source, status) where status is PASS, FAIL, WARN, or -."""
    tgt_ref, _, tgt_pin = target.rpartition('.')
    gnd_pin = is_gnd_net(net_name)
    role = part.get('RoutingRole', '')
    priority = part.get('Priority', 'normal').lower()
    place_rule = part.get('PlaceRule', '')

    limit_mm: float | None = None
    source = ''
    is_hard = True

    max_dist_raw = part.get('MaxDist_mm', '').strip()
    if max_dist_raw:
        tokens = [x.strip() for x in max_dist_raw.split('|')]
        tok = tokens[0] if len(tokens) == 1 else (tokens[anchor_index] if anchor_index < len(tokens) else '-')
        if tok and tok != '-':
            limit_mm = float(tok)
            source = 'MaxDist_mm'
    else:
        rule_mm, rule_pins = parse_rule_mm(place_rule)
        if rule_mm is not None and not is_wide_connector:
            pin_matches = (not rule_pins and not gnd_pin) or (tgt_pin in rule_pins)
            if pin_matches:
                limit_mm = rule_mm
                source = f'PlaceRule (<{rule_mm:g} mm)'

        if limit_mm is None and role in ROLE_DEFAULTS:
            prefixes, crit_lim, def_lim = ROLE_DEFAULTS[role]
            m_pref = re.match(r'^[A-Za-z]+', tgt_ref)
            pref = m_pref.group(0).upper() if m_pref else ''
            if pref in prefixes and not gnd_pin:
                limit_mm = crit_lim if priority == 'critical' else def_lim
                source = f'RoutingRole={role}'
                if is_wide_connector:
                    is_hard = False

    if limit_mm is None:
        return None, '', '-'
    if dist_mm <= limit_mm:
        return limit_mm, source, 'PASS'
    return limit_mm, source, ('FAIL' if is_hard else 'WARN')


def evaluate_bypass_ordering(
    ic_pin_caps: dict[str, list[dict]],
    tol_mm: float = 0.5,
) -> list[tuple[str, str]]:
    """Return list of (waiver_key, error_message) for inverted HF-vs-bulk bypass ordering."""
    issues: list[tuple[str, str]] = []
    for ic_pin, caps in sorted(ic_pin_caps.items()):
        hf_caps = [
            c for c in caps
            if c.get('role') == 'CAP_HF_BYPASS'
            or (c.get('cap_nf') is not None and c['cap_nf'] <= 220.0)
        ]
        bulk_caps = [
            c for c in caps
            if c.get('role') in ('CAP_LOCAL_BULK', 'CAP_BULK', 'CAP_REG_OUTPUT')
            or (c.get('cap_nf') is not None and c['cap_nf'] >= 4700.0)
        ]
        if not hf_caps or not bulk_caps:
            continue
        best_hf = min(hf_caps, key=lambda c: c['dist_mm'])
        best_bulk = min(bulk_caps, key=lambda c: c['dist_mm'])
        if best_hf['ref'] == best_bulk['ref']:
            continue
        if best_hf['dist_mm'] > best_bulk['dist_mm'] + tol_mm:
            key = f'BYPASS_ORDER:{ic_pin}'
            msg = (
                f"{key}: HF bypass {best_hf['ref']} ({best_hf['value']}, {best_hf['dist_mm']:.2f} mm) "
                f"is farther from {ic_pin} than bulk cap {best_bulk['ref']} "
                f"({best_bulk['value']}, {best_bulk['dist_mm']:.2f} mm; tol +{tol_mm:.2f} mm)"
            )
            issues.append((key, msg))
    return issues


def read_design(xml_path, rules_path=None):
    root = ET.parse(xml_path).getroot()
    constraints = {}
    if rules_path:
        for c in json.loads(rules_path.read_text(encoding='utf-8-sig'))['constraints']:
            if c['id'] in constraints:
                raise ValueError('Duplicate constraint ' + c['id'])
            constraints[c['id']] = c
    parts, nets, errors, jobs = {}, {}, [], []
    for c in root.findall('components/comp'):
        ref = c.attrib['ref']
        if not ref.strip() or ref in parts:
            raise ValueError('Missing or repeated reference ' + ref)
        props = {p.get('name') for p in c.findall('property')}
        if 'exclude_from_board' in props:
            continue
        fields = {}
        for f in c.findall('fields/field'):
            key = f.get('name')
            if key in FIELDS and key in fields:
                errors.append(f'{ref} duplicate {key}')
            fields[key] = (f.text or '').strip()
        item = {key: fields.get(key, '') for key in FIELDS}
        for key in OPTIONAL_FIELDS:
            item[key] = fields.get(key, '')
        item.update(
            Reference=ref,
            Value=c.findtext('value', ''),
            Footprint=c.findtext('footprint', ''),
            DNP='yes' if 'dnp' in props else 'no',
            IDs=(c.findtext('tstamps') or '').split(),
        )
        for key in FIELDS + ['Value', 'Footprint', 'IDs']:
            if not item[key]:
                errors.append(f'{ref} missing {key}')
        if item['Priority'] not in LEVELS:
            errors.append(f'{ref} invalid priority')
        rule = constraints.get(item['ConstraintID'])
        if rules_path and (not rule or rule.get('block') != item['Block']):
            errors.append(f'{ref} unknown constraint or wrong block')
        item['Acceptance'] = (rule or {}).get('test', '')
        parts[ref] = item
    if not parts:
        raise ValueError('No board components in XML')
    for group, net in enumerate(root.findall('nets/net'), 1):
        for node in net.findall('node'):
            key = node.attrib['ref'], node.attrib['pin']
            if key in nets:
                errors.append(f'Repeated net membership {key}')
            nets[key] = group
    if not nets:
        errors.append('No electrical connectivity exported')
    for ref, part in parts.items():
        anchors = [x.strip() for x in part['Anchor'].split('|')]
        pins = [x.strip() for x in part['LocalPad'].split('|')]
        if len(anchors) != len(pins):
            errors.append(f'{ref} unequal Anchor and LocalPad counts')
        if part.get('MaxDist_mm'):
            lims = [x.strip() for x in part['MaxDist_mm'].split('|')]
            if len(lims) not in (1, len(anchors)):
                errors.append(f'{ref} unequal MaxDist_mm and Anchor counts')
        for idx, (dest, pin) in enumerate(zip(anchors, pins)):
            src = (ref, pin)
            if dest.startswith('@'):
                if len(dest) < 2 or pin != '-':
                    errors.append(f'{ref} invalid mechanical pair {pin} {dest}')
                kind = 'feature'
            else:
                other, sep, number = dest.rpartition('.')
                dst = other, number
                if not sep or other not in parts or src == dst or src not in nets or nets.get(dst) != nets.get(src):
                    errors.append(f'{ref}.{pin} invalid electrical target {dest}')
                kind = 'electrical'
            jobs.append(dict(
                part,
                Target=dest,
                Pad=pin,
                Kind=kind,
                AnchorIndex=idx,
                AnchorCount=len(anchors),
                Center_mm='',
                Limit_mm='',
                LimitSource='',
                Status='-',
                Check='Verify fit and access' if kind == 'feature' else 'Inspect copper and return path',
            ))
    jobs.sort(key=lambda j: (
        j['Kind'] != 'feature',
        LEVELS.index(j['Priority']) if j['Priority'] in LEVELS else 99,
        j['Block'],
        j['Reference'],
        j['Target'],
    ))
    return parts, nets, jobs, errors


def measure(
    board_path,
    parts,
    nets,
    jobs,
    errors,
    mechanical=None,
    strict_gates=True,
    waivers=None,
    critical_nets_extra=None,
    min_plane_pct=100.0,
    bypass_order_tol=0.5,
    run_plane_check=True,
    allow_no_board_silk=False,
):
    import pcbnew

    board = pcbnew.LoadBoard(str(board_path.resolve()))
    fps, pads, mapped, reverse = {}, {}, {}, {}
    mech = mechanical or {}
    mounts = mech.get('mounts', {})
    waiver_map = dict(waivers or {})
    warnings: list[str] = []
    waived: list[str] = []
    seen = set()

    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref in mounts:
            if ref in seen or ref in parts:
                errors.append(ref + ' duplicate mechanical reference')
            seen.add(ref)
            origin = mech['pcb_origin_mm']
            target = mounts[ref]
            xy = fp.GetPosition()
            if math.dist([xy.x / 1e6 - origin[0], xy.y / 1e6 - origin[1]], target) > .001:
                errors.append(ref + ' mounting center mismatch')
            if not (fp.IsBoardOnly() and fp.IsLocked() and fp.IsExcludedFromBOM() and fp.IsExcludedFromPosFiles()):
                errors.append(ref + ' mechanical attributes changed')
            ps = list(fp.Pads())
            if len(ps) != 1 or ps[0].GetAttribute() != pcbnew.PAD_ATTRIB_NPTH or ps[0].GetNetCode() > 0:
                errors.append(ref + ' expected one nonplated hole')
            else:
                dr = ps[0].GetDrillSize()
                if any(abs(q / 1e6 - mech['mount_drill_mm']) > .001 for q in (dr.x, dr.y)) or ps[0].GetPosition() != xy:
                    errors.append(ref + ' wrong drill or offset')
            continue
        if ref in fps:
            errors.append(f'Duplicate footprint {ref}')
        fps[ref] = fp
        if ref not in parts:
            errors.append(f'{ref} board only, reconcile mechanical items')
            continue
        spec = parts[ref]
        if fp.GetPath().AsString().split('/')[-1] not in spec['IDs']:
            errors.append(f'{ref} stale symbol link')
        if fp.GetFPIDAsString() != spec['Footprint'] or fp.GetValue() != spec['Value']:
            errors.append(f'{ref} footprint or value differs')
        if fp.IsDNP() != (spec['DNP'] == 'yes'):
            errors.append(f'{ref} DNP differs')
        for key in FIELDS:
            try:
                value = fp.GetFieldText(key).strip()
            except KeyError:
                value = ''
            if value != spec[key]:
                errors.append(f'{ref} board field differs {key}')
        for pad in fp.Pads():
            key = ref, pad.GetNumber()
            pads.setdefault(key, []).append(pad)
            code = pad.GetNetCode()
            if key not in nets:
                if code > 0 and key[1]:
                    errors.append(f'{key} board net absent in XML')
                continue
            group = nets[key]
            if code <= 0 or mapped.setdefault(group, code) != code or reverse.setdefault(code, group) != group:
                errors.append(f'{key} missing, split or merged board net')
    for ref in mounts.keys() - seen:
        errors.append(ref + ' missing mount')
    for ref in parts.keys() - fps.keys():
        errors.append(f'{ref} missing footprint')
    for key in nets.keys() - pads.keys():
        if key[0] in parts:
            errors.append(f'{key} missing pad')

    def record_gate(key: str, msg: str, hard: bool = True) -> str:
        if hard and key in waiver_map:
            waived.append(f'{key}: {msg} [WAIVED: {waiver_map[key]}]')
            return 'WAIVED'
        if hard:
            errors.append(msg)
            return 'FAIL'
        warnings.append(msg)
        return 'WARN'

    ic_pin_caps: dict[str, list[dict]] = {}

    for j in jobs:
        if j['Kind'] == 'feature':
            continue
        a = pads.get((j['Reference'], j['Pad']), [])
        tgt_ref, _, tgt_pin = j['Target'].rpartition('.')
        b = pads.get((tgt_ref, tgt_pin), [])
        if not a or not b:
            errors.append(f"{j['Reference']} to {j['Target']} needs pad geometry")
            continue

        def distance(u, v):
            u, v = u.GetPosition(), v.GetPosition()
            return round(math.hypot(pcbnew.ToMM(u.x - v.x), pcbnew.ToMM(u.y - v.y)), 4)

        vals = sorted(distance(u, v) for u in a for v in b)
        j['Center_mm'] = vals[0]
        if len(vals) > 1:
            j['All_centers_mm'] = ' | '.join(map(str, vals))
            j['Check'] = 'Repeated pad numbers. Review each physical endpoint, switch contact and internal connection.'

        net_name = a[0].GetNetname() if a else ''
        if j['Reference'].upper().startswith('C') and tgt_ref.upper().startswith('U') and not is_gnd_net(net_name):
            ic_pin_caps.setdefault(j['Target'], []).append({
                'ref': j['Reference'],
                'role': j.get('RoutingRole', ''),
                'value': j.get('Value', ''),
                'cap_nf': parse_capacitance_nf(j.get('Value', '')),
                'dist_mm': vals[0],
                'net': net_name,
            })

        if strict_gates:
            tgt_fp = fps.get(tgt_ref)
            is_wide = bool(tgt_fp and tgt_ref.upper().startswith('J') and len(list(tgt_fp.Pads())) >= 20)
            limit_mm, source, status = evaluate_distance_rule(
                part=parts[j['Reference']],
                anchor_index=j['AnchorIndex'],
                anchor_count=j['AnchorCount'],
                target=j['Target'],
                dist_mm=vals[0],
                net_name=net_name,
                is_wide_connector=is_wide,
            )
            if limit_mm is not None:
                j['Limit_mm'] = limit_mm
                j['LimitSource'] = source
            pair_key = f"{j['Reference']}:{j['Target']}"
            inline_waiver = parts[j['Reference']].get('PlacementWaiver', '').strip()
            if inline_waiver and pair_key not in waiver_map:
                waiver_map[pair_key] = inline_waiver
            if status in ('FAIL', 'WARN'):
                msg = (
                    f"{j['Reference']}.{j['Pad']} -> {j['Target']} ({net_name}): "
                    f"{vals[0]:.2f} mm exceeds {limit_mm:.2f} mm ({source})"
                )
                j['Status'] = record_gate(pair_key, msg, hard=(status == 'FAIL'))
            else:
                j['Status'] = status

    # Strict board-level gates
    silenced_rules: list[str] = []
    board_silk_count = 0
    plane_report: dict[str, dict] = {}

    if strict_gates:
        # 1) Bypass capacitor ordering
        for key, msg in evaluate_bypass_ordering(ic_pin_caps, tol_mm=bypass_order_tol):
            record_gate(key, msg, hard=True)

        # 2) .kicad_pro DRC rule-integrity audit
        silenced_rules = audit_project_rules(board_path)
        if silenced_rules:
            record_gate(
                'DRC:SILENCED',
                'Critical DRC rules silenced to ignore in .kicad_pro: ' + ', '.join(silenced_rules),
                hard=True,
            )

        # 3) Board-level silkscreen markings (rev, PN, pinout/switch labels)
        for g in board.GetDrawings():
            if g.GetClass() == 'PCB_TEXT':
                lname = board.GetLayerName(g.GetLayer())
                if lname in ('F.Silkscreen', 'B.Silkscreen', 'F.SilkS', 'B.SilkS') and (g.GetText() or '').strip():
                    board_silk_count += 1
        if board_silk_count == 0 and not allow_no_board_silk:
            record_gate(
                'SILK:BOARD',
                'Zero board-level silkscreen markings (PCB_TEXT on F.SilkS/B.SilkS); add PN/Rev/pinout/switch labels or pass --allow-no-board-silk',
                hard=True,
            )

        # 4) 4+ layer critical-net reference plane & 0-via gate
        cu_layers = [board.GetLayerName(lid) for lid in board.GetEnabledLayers().CuStack()]
        if run_plane_check and len(cu_layers) >= 4:
            in1_gnd_polys = []
            for z in board.Zones():
                if z.GetIsRuleArea():
                    continue
                if board.GetLayerName(z.GetLayer()) == 'In1.Cu' and is_gnd_net(z.GetNetname()):
                    in1_gnd_polys.append(z.GetFilledPolysList(z.GetLayer()))

            tracks_by_net: dict[str, list] = {}
            vias_by_net: dict[str, int] = {}
            for item in board.GetTracks():
                net = item.GetNetname()
                if item.GetClass() == 'PCB_VIA':
                    vias_by_net[net] = vias_by_net.get(net, 0) + 1
                else:
                    tracks_by_net.setdefault(net, []).append(item)

            extra_set = set(critical_nets_extra or [])
            crit_nets = sorted(n for n in tracks_by_net if is_critical_net(n, extra_set))
            if crit_nets and not in1_gnd_polys:
                record_gate(
                    'PLANE:In1.Cu',
                    '4+ layer board has critical high-speed/switching nets but no filled In1.Cu GND plane',
                    hard=True,
                )
            elif in1_gnd_polys:
                for net in crit_nets:
                    segs = tracks_by_net.get(net, [])
                    vias = vias_by_net.get(net, 0)
                    hits, total = 0, 0
                    for s in segs:
                        if board.GetLayerName(s.GetLayer()) != 'F.Cu':
                            continue
                        x0, y0 = s.GetStart().x, s.GetStart().y
                        x1, y1 = s.GetEnd().x, s.GetEnd().y
                        d_mm = math.hypot(pcbnew.ToMM(x1 - x0), pcbnew.ToMM(y1 - y0))
                        steps = max(1, int(math.ceil(d_mm / 0.1)))
                        for i in range(steps + 1):
                            t = i / steps
                            pt = pcbnew.VECTOR2I(int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t)))
                            total += 1
                            if any(ps.Contains(pt) for ps in in1_gnd_polys):
                                hits += 1
                    pct = round(100.0 * hits / total, 2) if total else 100.0
                    plane_report[net] = {'f_cu_samples': total, 'over_in1_gnd_pct': pct, 'vias': vias}
                    if total > 0 and pct < min_plane_pct:
                        record_gate(
                            f'PLANE:{net}',
                            f'Critical net {net}: F.Cu over In1.Cu GND coverage is {pct:.1f}% ({hits}/{total}) < {min_plane_pct:.1f}%',
                            hard=True,
                        )
                    if vias > 0:
                        record_gate(
                            f'VIAS:{net}',
                            f'Critical high-speed/switching net {net} has {vias} via(s) (expected 0)',
                            hard=True,
                        )

    return {
        'warnings': warnings,
        'waived': waived,
        'silenced_drc_rules': silenced_rules,
        'board_silkscreen_texts': board_silk_count,
        'critical_net_planes': plane_report,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('xml', type=Path)
    parser.add_argument('output', type=Path, help='New report directory')
    parser.add_argument('--constraints', type=Path)
    parser.add_argument('--board', type=Path)
    parser.add_argument('--routing-roles', type=Path, help='routing-roles.csv for 1:1 RoutingRole parity check')
    parser.add_argument('--waivers', type=Path, help='JSON file of signed placement/plane/silk waivers')
    parser.add_argument('--critical-nets', default='', help='Comma-separated extra critical net names for 0-via / In1 GND plane check')
    parser.add_argument('--min-plane-pct', type=float, default=100.0, help='Minimum F.Cu over In1.Cu GND coverage %% (default: 100.0)')
    parser.add_argument('--bypass-order-tol', type=float, default=0.5, help='Tolerance (mm) for side-by-side HF vs. bulk bypass cap distance (default: 0.5)')
    parser.add_argument('--allow-no-board-silk', action='store_true', help='Waive board-level silkscreen text requirement')
    parser.add_argument('--no-plane-check', action='store_true', help='Skip 4+ layer In1.Cu reference plane & via check')
    parser.add_argument('--no-strict-gates', action='store_true', help='Run legacy structural checks only (disable tiered placement/DRC/plane hard gates)')
    args = parser.parse_args()

    parts, nets, jobs, errors = read_design(args.xml, args.constraints)

    if args.routing_roles:
        errors.extend(check_routing_role_parity(parts, load_routing_roles_csv(args.routing_roles)))

    gate_info = {
        'warnings': [],
        'waived': [],
        'silenced_drc_rules': [],
        'board_silkscreen_texts': None,
        'critical_net_planes': {},
    }
    if args.board:
        mechanical = json.loads(args.constraints.read_text(encoding='utf-8-sig')).get('mechanical') if args.constraints else None
        extra_nets = [x.strip() for x in args.critical_nets.split(',') if x.strip()]
        gate_info = measure(
            args.board,
            parts,
            nets,
            jobs,
            errors,
            mechanical=mechanical,
            strict_gates=not args.no_strict_gates,
            waivers=load_waivers(args.waivers),
            critical_nets_extra=extra_nets,
            min_plane_pct=args.min_plane_pct,
            bypass_order_tol=args.bypass_order_tol,
            run_plane_check=not args.no_plane_check,
            allow_no_board_silk=args.allow_no_board_silk,
        )

    sha_targets = {
        'xml': args.xml,
        'constraints': args.constraints,
        'board': args.board,
        'routing_roles': args.routing_roles,
        'waivers': args.waivers,
    }
    summary = dict(
        mode='board comparison' if args.board else 'schematic only',
        strict_gates=bool(args.board and not args.no_strict_gates),
        references=len(parts),
        dnp=sorted(k for k, p in parts.items() if p['DNP'] == 'yes'),
        critical_references=sum(p['Priority'] == 'critical' for p in parts.values()),
        electrical_pairs=sum(j['Kind'] == 'electrical' for j in jobs),
        mechanical_checks=sum(j['Kind'] == 'feature' for j in jobs),
        constraints_checked=bool(args.constraints),
        routing_roles_checked=bool(args.routing_roles),
        silenced_drc_rules=gate_info['silenced_drc_rules'],
        board_silkscreen_texts=gate_info['board_silkscreen_texts'],
        critical_net_planes=gate_info['critical_net_planes'],
        warnings=sorted(gate_info['warnings']),
        waived=sorted(gate_info['waived']),
        errors=sorted(errors),
        structural_status='REVIEW' if errors else 'PASS',
        remaining='Verify actual routing, enclosure fit, native DRC/parity, and assembly separately.',
        sha256={k: hashlib.sha256(v.read_bytes()).hexdigest() for k, v in sha_targets.items() if v},
    )
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output / 'placement-tasks.csv').open('w', encoding='utf-8-sig', newline='') as f:
        columns = (
            'Reference Function Priority Kind Pad Target Center_mm All_centers_mm '
            'Limit_mm LimitSource Status RoutingRole PlaceRule Check ConstraintID '
            'Acceptance Evidence Block DNP Value Footprint'
        ).split()
        out = csv.DictWriter(f, fieldnames=columns, extrasaction='ignore')
        out.writeheader()
        out.writerows(jobs)
    report = json.dumps(summary, indent=2, ensure_ascii=False)
    (args.output / 'summary.json').write_text(report + '\n', encoding='utf-8')
    print(report)
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
