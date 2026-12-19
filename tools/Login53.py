"""Archive a sign-in and import its verified read service times into a new matrix."""
import sys
from pathlib import Path
from diagnostics.Capture53 import capture
from Optimize import optimize

def run(src,archive,output,legacy):
    from datetime import datetime
    files=('GDI-Launcher.log','GDI-Frames.log','GDI-Live.bin')
    stamp=datetime.fromisoformat((src/files[0]).read_text().split()[0])
    prior=archive/('Login-'+stamp.strftime('%Y%m%d-%H%M%S-%f'))
    if (prior/'verified').exists() and all((prior/f).read_bytes()==(src/f).read_bytes() for f in files):
        print('Already archived. Checking simulation import.')
    else:
        capture(src,archive,'Login')
    count=len(list(archive.glob('Login-*/verified')))
    dest=output/('login-'+str(count))
    if not dest.exists():
        from tempfile import TemporaryDirectory
        with TemporaryDirectory(dir=output) as temp:
            staging=Path(temp)/'matrix'
            optimize(src/'10.gt',staging,archive.parent,legacy)
            staging.rename(dest)
    import json
    cases=json.loads((dest/'delays.json').read_text())
    if not all('5C3-'+str(i) in cases for i in range(1,count+1)):
        raise ValueError('Missing replay data')
    print('OK - imported',count,'/ 3',dest)

if __name__=='__main__':run(*(Path(x) for x in sys.argv[1:]))
