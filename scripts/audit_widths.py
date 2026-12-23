"""Read-only KiCad width audit. Run export with KiCad Python, audit with Python + Shapely 2."""
import csv, hashlib, json, math, sys
from pathlib import Path
from collections import defaultdict, Counter


def export(source, output):
    import pcbnew as p
    board = p.LoadBoard(str(source.resolve()))
    tracks, contacts = [], []
    layers = list(board.GetEnabledLayers().CuStack())
    def xy(q):
        return [q.x / 1e6, q.y / 1e6]
    for t in board.GetTracks():
        net = t.GetNetname()
        if isinstance(t, p.PCB_VIA):
            for layer in layers:
                if t.IsOnLayer(layer):
                    contacts.append([net, board.GetLayerName(layer), "via", xy(t.GetPosition()),
                                     t.GetWidth(layer)/2e6, t.m_Uuid.AsString()])
        elif isinstance(t, p.PCB_ARC):
            raise ValueError("Arc track needs separate review, conversion unsupported")
        else:
            tracks.append([net, board.GetLayerName(t.GetLayer()), xy(t.GetStart()),
                           xy(t.GetEnd()), t.GetWidth()/1e6, t.m_Uuid.AsString()])
    for pad in board.GetPads():
        for layer in layers:
            if not pad.IsOnLayer(layer):
                continue
            poly = pad.GetEffectivePolygon(layer)
            name = pad.GetParentFootprint().GetReference()+"."+pad.GetNumber()
            for i in range(poly.OutlineCount()):
                ring = poly.COutline(i)
                contacts.append([pad.GetNetname(), board.GetLayerName(layer), "pad",
                                 [xy(ring.CPoint(j)) for j in range(ring.PointCount())], 0, name])
    output.write_text(json.dumps(dict(sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                                      tracks=sorted(tracks), contacts=sorted(contacts))), encoding="utf8")


def table(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def analyze(source, output, threshold):
    from shapely import Point, LineString, Polygon, STRtree
    if not 0 < threshold < math.inf:
        raise ValueError("Supply a positive review threshold in mm")
    data = json.loads(source.read_text(encoding="utf8"))
    output.mkdir(exist_ok=True, parents=True)
    by_layer, contacts = defaultdict(list), defaultdict(list)
    for net, layer, a, b, w, uid in data['tracks']:
        if a == b or w <= 0:
            raise ValueError("Degenerate track "+uid)
        by_layer[net, layer].append((LineString([a,b]), w, uid))
    for net, layer, kind, shape, r, name in data['contacts']:
        geom = Point(shape).buffer(r, quad_segs=32) if kind == 'via' else Polygon(shape)
        contacts[net, layer].append((geom, 'via' if kind=='via' else name))
    runs, pieces, stats = [], [], []
    for (net, layer), lines in sorted(by_layer.items()):
        tree = STRtree([t[0] for t in lines])
        pads = contacts[net, layer]
        spots = STRtree([t[0] for t in pads])
        edges, adj, labels = [], defaultdict(list), defaultdict(set)
        for i, (line, width, uid) in enumerate(lines):
            points = set(line.coords)
            for j in sorted(tree.query(line, predicate='dwithin', distance=5e-7)):
                if j == i:
                    continue
                cross = line.intersection(lines[j][0])
                points.update(cross.coords)
                # Roundoff can otherwise hide a T-junction on a diagonal.
                for q in lines[j][0].coords:
                    if line.distance(Point(q)) < 5e-7:
                        points.add(q)
            for j in sorted(spots.query(line, predicate='intersects')):
                shape, name = pads[j]
                clip = line.intersection(shape)
                # A pass-through contact with neither end on the pad is still a tap.
                if not any(shape.covers(Point(q)) for q in line.coords):
                    p = clip.representative_point() if clip.geom_type=='Point' else clip.interpolate(.5, normalized=True)
                    points.add(tuple(p.coords[0]))
                    labels[tuple(round(v,6) for v in p.coords[0])].add(name)
            points = {tuple(round(v,6) for v in q) for q in points}
            points = sorted(points, key=lambda pt: line.project(Point(pt)))
            for a,b in zip(points,points[1:]):
                for pt in (a,b):
                    adj[pt].append(len(edges))
                    labels[pt].update(pads[j][1] for j in spots.query(Point(pt), predicate='intersects'))
                edges.append((a,b,width,uid))
        def stop(pt):
            return len(adj[pt])!=2 or bool(labels[pt])
        def tag(pt):
            return '+'.join(sorted(labels[pt])) or {1:'end',2:'loop'}.get(len(adj[pt]),'tap')
        unused = set(range(len(edges)))
        changes = 0
        count = len(runs)
        for start in sorted(adj, key=lambda p:(not stop(p),p)):
            for idx in adj[start]:
                if idx not in unused:
                    continue
                path, widths, lengths = [], [], []
                ref = 'R%04d' % (len(runs)+1)
                pt = start
                while idx in unused:
                    unused.remove(idx)
                    a,b,w,uid = edges[idx]
                    end = b if pt==a else a
                    path.append(uid)
                    if not widths or widths[-1]!=w:
                        widths.append(w)
                    length = math.dist(pt,end)
                    lengths.append((length,w))
                    pieces.append(dict(id=ref,net=net,layer=layer,x=pt[0],y=pt[1],
                                       x2=end[0],y2=end[1],width=w,uuid=uid))
                    if stop(end):
                        break
                    pt=end
                    idx=next((k for k in adj[pt] if k in unused),-1)
                n = len(widths)-1 + int(start==end and not stop(start) and widths[-1]!=widths[0])
                changes+=n
                runs.append(dict(id=ref,net=net,layer=layer,start=tag(start),x=start[0],y=start[1],
                                 end=tag(end),x2=end[0],y2=end[1],changes=n,
                                 min_mm=min(widths),max_mm=max(widths),
                                 length_mm=round(sum(l for l,w in lengths),5),
                                 below_mm=round(sum(l for l,w in lengths if w<threshold),5),
                                 widths=' / '.join(map(str,widths))))
        assert not unused
        assert changes == sum(not stop(pt) and edges[ids[0]][2]!=edges[ids[1]][2] for pt,ids in adj.items())
        original = sum(t.length for t,w,u in lines)
        assert abs(original-sum(math.dist(a,b) for a,b,w,u in edges)) < 1e-6
        stats.append(dict(net=net,layer=layer,tracks=len(lines),runs=len(runs)-count,changes=changes,
                          mixed=sum(r['changes']>0 for r in runs[count:]),length_mm=round(original,5),
                          below_mm=round(sum(t.length for t,w,u in lines if w<threshold),5),
                          min_mm=min(w for t,w,u in lines),max_mm=max(w for t,w,u in lines)))
    assert {t[-1] for t in data['tracks']} == {t['uuid'] for t in pieces}
    for name,rows in [('runs',runs),('pieces',pieces),('nets',stats)]:
        table(output/(name+'.csv'),rows)
    summary = dict(sha256=data['sha256'],threshold_mm=threshold,nets=len(set(s['net'] for s in stats)),
                   vias=len(set(c[-1] for c in data['contacts'] if c[2]=='via')),
                   tracks=len(data['tracks']),runs=len(runs),mixed=sum(s['mixed'] for s in stats),
                   changes=sum(s['changes'] for s in stats),histogram=dict(sorted(Counter(r['changes'] for r in runs).items())))
    (output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    print(summary)


if __name__ == '__main__':
    if sys.argv[1:2]==['export'] and len(sys.argv)==4:
        export(Path(sys.argv[2]),Path(sys.argv[3]))
    elif sys.argv[1:2]==['audit'] and len(sys.argv)==5:
        analyze(Path(sys.argv[2]),Path(sys.argv[3]),float(sys.argv[4]))
    else:
        sys.exit("export board.kicad_pcb geometry.json | audit geometry.json out_dir review_threshold_mm")
