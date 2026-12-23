"""Sample the opposite layer under front and rear traces. Run using KiCad Python."""
import pcbnew as p
from pathlib import Path
import math,sys,csv
def sample(board,ground,nets):
    zones={l:[] for l in [p.F_Cu,p.B_Cu]}
    for z in board.Zones():
        if z.GetIsRuleArea() or z.GetNetname()!=ground:continue
        if not z.IsFilled():raise ValueError("Refill ground first")
        for l in zones:
            if z.IsOnLayer(l):zones[l].append(z.GetFilledPolysList(l))
    seen=set()
    for t in board.GetTracks():
        n=t.GetNetname()
        if isinstance(t,p.PCB_VIA) or n not in nets:continue
        seen.add(n)
        l=p.B_Cu if t.GetLayer()==p.F_Cu else p.F_Cu
        a,b=t.GetStart(),t.GetEnd()
        count=math.ceil(t.GetLength()/100000)
        for i in range(count):
            f=(i+.5)/count
            q=p.VECTOR2I(round(a.x+(b.x-a.x)*f),round(a.y+(b.y-a.y)*f))
            yield [n,board.GetLayerName(l),q.x/1e6,q.y/1e6,int(any(s.Contains(q) for s in zones[l]))]
    if seen!=nets:raise ValueError("Missing tracks for "+str(nets-seen))
if __name__=="__main__":
    path,out,ground,*nets=sys.argv[1:]
    if not nets:raise ValueError("Specify net names")
    board=p.LoadBoard(str(Path(path).resolve()))
    data=list(sample(board,ground,set(nets)))
    with open(out,"w",newline="",encoding="utf-8") as f:
        writer=csv.writer(f)
        writer.writerow(["Net","Reference layer","X mm","Y mm","Ground fill"])
        writer.writerows(data)
    for n in nets:
        vals=[row[-1] for row in data if row[0]==n]
        print(n,sum(vals),len(vals))
