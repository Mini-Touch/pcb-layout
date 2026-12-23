"""Audit staged routing using KiCad DRC JSON and a per-net open-count budget."""
import json, sys, re, csv
from collections import Counter
from pathlib import Path
def counts(report):
    result=Counter()
    for entry in report["unconnected_items"]:
        names={m for obj in entry["items"] for m in re.findall(r"\[([^\]]+)\]",obj["description"])}
        if len(names)!=1:
            raise ValueError("Check ambiguous net in "+str(entry))
        result[names.pop()]+=1
    return result

def review(dr,budget):
    if dr["violations"] or dr["schematic_parity"]:
        raise ValueError("Review DRC and parity")
    after=counts(dr)
    baseline=budget["before"]
    targets=set(budget["close"])
    if not targets or targets-set(baseline):
        raise ValueError("Missing or unknown closure target")
    bad={n:c for n,c in after.items() if n in targets or c>baseline.get(n,0)}
    if bad:
        raise ValueError("New, increased or unresolved target opens "+str(bad))
    return after

if __name__=="__main__":
    report,limits,out=map(Path,sys.argv[1:])
    data,policy=[json.loads(f.read_text(encoding="utf-8-sig")) for f in (report,limits)]
    after=review(data,policy)
    with out.open("w",encoding="utf-8",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow(["Net","Before","After","Target"])
        for n in sorted(policy["before"]):
            writer.writerow([n,policy["before"][n],after[n],int(n in policy["close"])])
    print("Selected nets closed",len(policy["close"]),"Remaining opens",sum(after.values()))
