"""Archive a sign-in and import its verified read service times into a new matrix."""
import sys
from pathlib import Path
from diagnostics.Capture53 import capture
from Optimize import optimize

def run(src,archive,output,legacy):
    capture(src,archive,'Login')
    count=len(list(archive.glob('Login-*/verified')))
    dest=output/('login-'+str(count))
    optimize(src/'10.gt',dest,archive.parent,legacy)
    import json
    cases=json.loads((dest/'delays.json').read_text())
    if not all('5C3-'+str(i) in cases for i in range(1,count+1)):
        raise ValueError('Missing replay data')
    print('OK - imported',count,'/ 3',dest)

if __name__=='__main__':run(*(Path(x) for x in sys.argv[1:]))
