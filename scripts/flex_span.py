"""Screen one parallel row through a single flex span. Distances are mm."""
import argparse
import csv
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import xml.etree.ElementTree as ET


def number(value, signed=False):
    x = Decimal(str(value))
    if not x.is_finite() or (not signed and x <= 0):
        raise ValueError(f"Invalid dimension: {value!r}")
    return x


def crossings(xml, side):
    root = ET.parse(xml)
    refs = [c.get("ref") for c in root.findall("components/comp")]
    all_refs = set(refs)
    if not all_refs or len(refs) != len(all_refs) or not all(refs):
        raise ValueError("Missing or repeated references in XML")
    group = [s.strip() for s in side.split(",")]
    selected = set(group)
    if len(group) != len(selected) or not selected < all_refs:
        raise ValueError(f"Use distinct references on one side only. Unknown: {sorted(selected-all_refs)}")
    used, result = set(), set()
    for net in root.findall("nets/net"):
        name = net.get("name")
        if not name or name in used:
            raise ValueError(f"Missing or repeated net name: {name!r}")
        used.add(name)
        nodes = {node.get("ref") for node in net.findall("node")}
        if not nodes or not nodes <= all_refs:
            raise ValueError(f"Unknown or empty membership on {name}")
        if nodes & selected and nodes - selected:
            result.add(name)
    if not result:
        raise ValueError("No crossing nets. Check the partition and XML export.")
    return result, used


def check(args):
    required, names = crossings(args.xml, args.side)
    width, gap, edge = map(number, (args.width, args.gap, args.edge))
    origin = number(args.origin, True) if args.origin is not None else None
    lanes = {}
    with args.csv.open(encoding="utf-8-sig", newline="") as src:
        reader = csv.DictReader(src)
        headers = reader.fieldnames or []
        if len(set(headers)) != len(headers) or not {"Net", "Width_mm"} <= set(headers):
            raise ValueError("Expected distinct CSV columns including Net and Width_mm")
        for row in reader:
            name = (row["Net"] or "").strip()
            if not name or None in row:
                raise ValueError(f"Malformed CSV row {reader.line_num}")
            if not name.startswith("/") and "/" + name in names:
                if name in names:
                    raise ValueError(f"Ambiguous net {name}. Rename conflicting global/local nets.")
                name = "/" + name
            if name in lanes:
                raise ValueError(f"Duplicate net {name}")
            pos = None if origin is None else number(row.get("CenterY_mm"), True) - origin
            lanes[name] = (number(row["Width_mm"]), pos)
    if set(lanes) != required:
        raise ValueError(f"Missing {sorted(required-lanes.keys())}, extra {sorted(lanes.keys()-required)}")
    span = sum(w for w, _ in lanes.values()) + gap * (len(lanes) - 1)
    margin = (width - span) / 2
    measured_gap = None
    if origin is not None:
        intervals = sorted((p-w/2, p+w/2) for w, p in lanes.values())
        margin = min(intervals[0][0], width-intervals[-1][1])
        measured_gap = min((b[0]-a[1] for a, b in zip(intervals, intervals[1:])), default=None)
    return {
        "crossing_nets": sorted(lanes),
        "mode": "fixed centers" if origin is not None else "centered estimate",
        "minimum_width_mm": str(span + 2 * edge),
        "edge_margin_mm": str(margin),
        "actual_min_gap_mm": None if measured_gap is None else str(measured_gap),
        "spacing_fits": margin >= edge and (measured_gap is None or measured_gap >= gap)
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml", type=Path, help="KiCad XML netlist")
    parser.add_argument("csv", type=Path, help="Net,Width_mm and optional CenterY_mm")
    parser.add_argument("--side", required=True, help="Comma-separated references on one side")
    for option in ("width", "gap", "edge"):
        parser.add_argument("--" + option, required=True, help=f"Positive {option} in mm")
    parser.add_argument("--origin", help="Strip lower coordinate in CenterY_mm frame")
    try:
        report = check(parser.parse_args())
    except (OSError, ValueError, InvalidOperation, ET.ParseError, csv.Error) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["spacing_fits"] else 1)
