"""Audit one ordered chain of straight KiCad tracks. Run with KiCad Python."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path


def chain(board, net, layer, start, end):
    import pcbnew as pcb

    edges = defaultdict(list)
    vias = set()
    for item in board.GetTracks():
        if item.GetNetname() != net or not item.IsOnLayer(layer):
            continue
        a, b = tuple(item.GetStart()), tuple(item.GetEnd())
        if isinstance(item, pcb.PCB_VIA):
            vias.add(a)
            continue
        edges[a].append((b, item))
        edges[b].append((a, item))

    for pos, q, track in unique_span(edges, vias, start, end):
        if isinstance(track, pcb.PCB_ARC):
            raise ValueError("Only straight tracks are supported")
        yield pos, q, track.GetWidth()


def unique_span(edges, vias, start, end):
    # A branch may start at a junction. Stop each walk at the next split or via.
    if start == end:
        raise ValueError("Select distinct endpoints")
    matches = []
    for first, track in edges.get(start, ()):
        path = [(start, first, track)]
        seen = {start}
        prev, pos = start, first
        while pos != end and pos not in seen and pos not in vias:
            if len(edges[pos]) != 2:
                break
            options = [(q, t) for q, t in edges[pos] if q != prev]
            if len(options) != 1:
                break
            q, track = options[0]
            path.append((pos, q, track))
            seen.add(pos)
            prev, pos = pos, q
        if pos == end:
            matches.append(path)
    if len(matches) != 1:
        raise ValueError(f"Expected one span from {mm(start)} to {mm(end)} mm. "
                         "Split at junctions or vias and check for alternate paths.")
    return matches[0]


def mm(point):
    return [v / 1e6 for v in point]


def summarize(tracks, preferred):
    runs = []
    for a, b, width in tracks:
        if width <= 0 or a == b:
            raise ValueError("Degenerate track")
        if not runs or runs[-1]["width_mm"] != width / 1e6:
            runs.append(dict(start_mm=mm(a), width_mm=width / 1e6, length_mm=0.0))
        runs[-1]["length_mm"] += math.dist(a, b) / 1e6
        runs[-1]["end_mm"] = mm(b)
    if not runs:
        raise ValueError("Select distinct endpoints")
    return dict(changes=len(runs)-1, minimum_mm=min(r["width_mm"] for r in runs),
                length_mm=sum(r["length_mm"] for r in runs),
                below_preferred_mm=sum(r["length_mm"] for r in runs if r["width_mm"] < preferred),
                squares=sum(r["length_mm"]/r["width_mm"] for r in runs), runs=runs)


def main():
    import pcbnew as pcb

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("board", type=Path)
    p.add_argument("net")
    p.add_argument("layer")
    for flag in ("start", "end"):
        p.add_argument("--"+flag, nargs=2, type=float, required=True, metavar=("X_MM","Y_MM"))
    p.add_argument("--preferred", type=float, required=True)
    p.add_argument("--minimum", type=float, required=True)
    p.add_argument("--max-changes", type=int, required=True)
    p.add_argument("--max-neck-mm", type=float, required=True, help="Total below preferred")
    a = p.parse_args()
    if not (0 < a.minimum <= a.preferred < math.inf and a.max_changes >= 0
            and 0 <= a.max_neck_mm < math.inf):
        p.error("Check width, transition and length limits")
    board = pcb.LoadBoard(str(a.board.resolve(strict=True)))
    layers = {board.GetLayerName(i):i for i in board.GetEnabledLayers().CuStack()}
    if a.layer not in layers:
        p.error("Select an enabled copper layer")
    start, end = [tuple(round(x*1e6) for x in pt) for pt in (a.start,a.end)]
    try:
        data = summarize(chain(board,a.net,layers[a.layer],start,end),a.preferred)
    except ValueError as exc:
        p.error(str(exc))
    failed = []
    if data["changes"] > a.max_changes:
        failed.append("transition count")
    if data["minimum_mm"] < a.minimum:
        failed.append("width floor")
    if data["below_preferred_mm"] > a.max_neck_mm + 1e-9:
        failed.append("neck length")
    print(json.dumps(dict(net=a.net,layer=a.layer,failed=failed,**data),indent=2))
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
