"""Bind a fixed byte preset to trusted GT04 data. Keep the output private."""
import hashlib,itertools,json,sys,tomllib
from pathlib import Path
from Optimize import inspect,profile

def bind(source,preset,model,dest):
    settings=tomllib.loads(preset.read_text())
    start,cap=settings['startBytes'],settings['budgetBytes']
    header,fps,sizes=inspect(source)
    if (start not in list(itertools.accumulate(sizes))[:-1]
            or not max(max(sizes),start)<=cap<=512<<20):
        raise ValueError('Incompatible start boundary or budget')
    with source.open('rb') as f:
        sha=hashlib.file_digest(f,'sha256').hexdigest()
    base=json.loads(model.read_text())
    if base['sha256']!=sha or base['fps']!=fps:
        raise ValueError('Model source mismatch')
    import csv
    with model.with_name('matrix.csv').open() as f:
        rows=[{k:(v if k=='case' else float(v) if '.' in v else int(v)) for k,v in row.items()}
              for row in csv.DictReader(f) if int(row['startBytes'])==start
              and int(row['capacity'])==min(cap,sum(sizes))]
    if not rows or any(r['case'] not in {e['case'] for e in base['expected']} for r in rows):
        raise ValueError('Missing model data')
    base.update(startBytes=start,capacityBytes=cap,effectiveBytes=min(cap,sum(sizes)),
                expected=rows,primary=[r['case'] for r in rows if r['case'].startswith('5C-')])
    with dest.open('xb') as f:
        f.write(profile(header,fps,start,cap,base))

if __name__=='__main__':bind(*map(Path,sys.argv[1:]))
