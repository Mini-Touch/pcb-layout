"""Read a KiCad XML netlist and optionally a board. Write review tasks only."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

FIELDS = 'Function Block Anchor LocalPad Priority PlaceRule ConstraintID Evidence'.split()
LEVELS = ('critical', 'high', 'normal', 'low')


def read_design(xml_path, rules_path=None):
    root = ET.parse(xml_path).getroot()
    constraints = {}
    if rules_path:
        for c in json.loads(rules_path.read_text(encoding="utf-8-sig"))["constraints"]:
            if c["id"] in constraints:
                raise ValueError("Duplicate constraint " + c["id"])
            constraints[c["id"]] = c
    parts, nets, errors, jobs = {}, {}, [], []
    for c in root.findall('components/comp'):
        ref = c.attrib["ref"]
        if not ref.strip() or ref in parts:
            raise ValueError("Missing or repeated reference " + ref)
        props = {p.get('name') for p in c.findall('property')}
        if 'exclude_from_board' in props:
            continue
        fields = {}
        for f in c.findall('fields/field'):
            key = f.get('name')
            if key in FIELDS and key in fields:
                errors.append(f"{ref} duplicate {key}")
            fields[key] = (f.text or '').strip()
        item = {key: fields.get(key, '') for key in FIELDS}
        item.update(Reference=ref, Value=c.findtext('value',''), Footprint=c.findtext('footprint',''),
                    DNP='yes' if 'dnp' in props else 'no', IDs=(c.findtext('tstamps') or '').split())
        for key in FIELDS + ['Value','Footprint','IDs']:
            if not item[key]:
                errors.append(f"{ref} missing {key}")
        if item['Priority'] not in LEVELS:
            errors.append(f"{ref} invalid priority")
        rule = constraints.get(item['ConstraintID'])
        if rules_path and (not rule or rule.get('block') != item['Block']):
            errors.append(f"{ref} unknown constraint or wrong block")
        item['Acceptance'] = (rule or {}).get('test', '')
        parts[ref] = item
    if not parts:
        raise ValueError("No board components in XML")
    for group, net in enumerate(root.findall('nets/net'), 1):
        for node in net.findall("node"):
            key = node.attrib['ref'], node.attrib['pin']
            if key in nets:
                errors.append(f"Repeated net membership {key}")
            nets[key] = group
    if not nets:
        errors.append("No electrical connectivity exported")
    for ref, part in parts.items():
        anchors = [x.strip() for x in part['Anchor'].split('|')]
        pins = [x.strip() for x in part['LocalPad'].split('|')]
        if len(anchors) != len(pins):
            errors.append(f"{ref} unequal Anchor and LocalPad counts")
        for dest, pin in zip(anchors, pins):
            src = (ref, pin)
            if dest.startswith('@'):
                if len(dest) < 2 or pin != '-':
                    errors.append(f"{ref} invalid mechanical pair {pin} {dest}")
                kind = 'feature'
            else:
                other, sep, number = dest.rpartition('.')
                dst = other, number
                if not sep or other not in parts or src == dst or src not in nets or nets.get(dst) != nets.get(src):
                    errors.append(f"{ref}.{pin} invalid electrical target {dest}")
                kind = 'electrical'
            jobs.append(dict(part, Target=dest, Pad=pin, Kind=kind, Center_mm='',
                             Check='Verify fit and access' if kind=='feature' else 'Inspect copper and return path'))
    jobs.sort(key=lambda j: (j['Kind']!='feature', LEVELS.index(j['Priority']) if j['Priority'] in LEVELS else 99,
                             j['Block'],j['Reference'],j['Target']))
    return parts, nets, jobs, errors


def measure(board_path, parts, nets, jobs, errors, mechanical=None):
    import pcbnew
    board = pcbnew.LoadBoard(str(board_path.resolve()))
    fps, pads, mapped, reverse = {}, {}, {}, {}
    mech = mechanical or {}
    mounts = mech.get('mounts', {})
    seen = set()
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref in mounts:
            if ref in seen or ref in parts:
                errors.append(ref+' duplicate mechanical reference')
            seen.add(ref)
            origin=mech['pcb_origin_mm']
            target=mounts[ref]
            xy=fp.GetPosition()
            if math.dist([xy.x/1e6-origin[0], xy.y/1e6-origin[1]],target)>.001:
                errors.append(ref+' mounting center mismatch')
            if not (fp.IsBoardOnly() and fp.IsLocked() and fp.IsExcludedFromBOM() and fp.IsExcludedFromPosFiles()):
                errors.append(ref+' mechanical attributes changed')
            ps=list(fp.Pads())
            if len(ps)!=1 or ps[0].GetAttribute()!=pcbnew.PAD_ATTRIB_NPTH or ps[0].GetNetCode()>0:
                errors.append(ref+' expected one nonplated hole')
            else:
                dr=ps[0].GetDrillSize()
                if any(abs(q/1e6-mech['mount_drill_mm'])>.001 for q in (dr.x,dr.y)) or ps[0].GetPosition()!=xy:
                    errors.append(ref+' wrong drill or offset')
            continue
        if ref in fps:
            errors.append(f"Duplicate footprint {ref}")
        fps[ref] = fp
        if ref not in parts:
            errors.append(f"{ref} board only, reconcile mechanical items")
            continue
        spec = parts[ref]
        if fp.GetPath().AsString().split('/')[-1] not in spec['IDs']:
            errors.append(f"{ref} stale symbol link")
        if fp.GetFPIDAsString() != spec['Footprint'] or fp.GetValue() != spec['Value']:
            errors.append(f"{ref} footprint or value differs")
        if fp.IsDNP() != (spec['DNP']=='yes'):
            errors.append(f"{ref} DNP differs")
        for key in FIELDS:
            try:
                value = fp.GetFieldText(key).strip()
            except KeyError:
                value = ''
            if value != spec[key]:
                errors.append(f"{ref} board field differs {key}")
        for pad in fp.Pads():
            key = ref, pad.GetNumber()
            pads.setdefault(key, []).append(pad)
            code = pad.GetNetCode()
            if key not in nets:
                if code > 0 and key[1]:
                    errors.append(f"{key} board net absent in XML")
                continue
            group = nets[key]
            if code <= 0 or mapped.setdefault(group,code)!=code or reverse.setdefault(code,group)!=group:
                errors.append(f"{key} missing, split or merged board net")
    for ref in mounts.keys() - seen:
        errors.append(ref+' missing mount')
    for ref in parts.keys() - fps.keys():
        errors.append(f"{ref} missing footprint")
    for key in nets.keys() - pads.keys():
        if key[0] in parts:
            errors.append(f"{key} missing pad")
    for j in jobs:
        if j['Kind']=='feature':
            continue
        a = pads.get((j['Reference'], j['Pad']), [])
        b = pads.get(tuple(j['Target'].rsplit('.',1)), [])
        if not a or not b:
            errors.append(f"{j['Reference']} to {j['Target']} needs pad geometry")
            continue
        def distance(u,v):
            u,v=u.GetPosition(),v.GetPosition()
            return round(math.hypot(pcbnew.ToMM(u.x-v.x),pcbnew.ToMM(u.y-v.y)),4)
        vals=sorted(distance(u,v) for u in a for v in b)
        j['Center_mm']=vals[0]
        if len(vals)>1:
            j['All_centers_mm']=' | '.join(map(str,vals))
            j['Check']='Repeated pad numbers. Review each physical endpoint, switch contact and internal connection.'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('xml',type=Path)
    parser.add_argument('output',type=Path,help='New report directory')
    parser.add_argument('--constraints',type=Path)
    parser.add_argument('--board',type=Path)
    args = parser.parse_args()
    parts, nets, jobs, errors = read_design(args.xml,args.constraints)
    if args.board:
        mechanical = json.loads(args.constraints.read_text(encoding="utf-8-sig")).get('mechanical') if args.constraints else None
        measure(args.board,parts,nets,jobs,errors,mechanical)
    summary = dict(mode='board comparison' if args.board else 'schematic only',
                   references=len(parts), dnp=sorted(k for k,p in parts.items() if p['DNP']=='yes'),
                   critical_references=sum(p['Priority']=='critical' for p in parts.values()),
                   electrical_pairs=sum(j['Kind']=='electrical' for j in jobs),
                   mechanical_checks=sum(j['Kind']=='feature' for j in jobs),
                   constraints_checked=bool(args.constraints),errors=sorted(errors),
                   structural_status='REVIEW' if errors else 'PASS',
                   remaining='Verify actual routing, return paths, enclosure, DRC and assembly separately.',
                   sha256={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in vars(args).items()
                           if v and k!='output'})
    args.output.mkdir(parents=True,exist_ok=False)
    with (args.output/'placement-tasks.csv').open('w',encoding='utf-8-sig',newline='') as f:
        columns = 'Reference Function Priority Kind Pad Target Center_mm All_centers_mm PlaceRule Check ConstraintID Acceptance Evidence Block DNP Value Footprint'.split()
        out = csv.DictWriter(f,fieldnames=columns,extrasaction='ignore')
        out.writeheader()
        out.writerows(jobs)
    report = json.dumps(summary,indent=2,ensure_ascii=False)
    (args.output/'summary.json').write_text(report+'\n',encoding='utf-8')
    print(report)
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
