"""Print applicable routing documents for a Ref,RoutingRole CSV. No copper validation."""
import csv,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'references/routing-roles'
known={p.parent.name for p in root.glob('*/README.md')}
def resolve(file):
    seen=set()
    with Path(file).open(encoding='utf-8-sig',newline='') as fp:
        for row in csv.DictReader(fp):
            ref=(row.get('Ref') or '').strip()
            roles=[s.strip() for s in (row.get('RoutingRole') or '').split('|')]
            if not ref or ref in seen or len(roles)!=len(set(roles)) or set(roles)-known:
                raise ValueError(f'Check reference or roles {ref!r} {roles!r}')
            seen.add(ref)
            yield ref,[root/k/'README.md' for k in roles]
    if not seen:raise ValueError('Missing role rows')
if __name__=='__main__':
    for ref,docs in resolve(sys.argv[1]):
        print(ref,*(str(p) for p in docs))
