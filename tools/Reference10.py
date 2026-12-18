"""Separate, reboot-keyed 10 fps baseline. Run after sign-in, never at startup."""
import csv,datetime as dt,hashlib,json,struct,subprocess,sys,tempfile
from pathlib import Path
from diagnostics.Capture53 import capture
from Optimize import optimize

def environment():
    cmd="""$ErrorActionPreference='Stop'
$s=Get-Service WSearch
$t=(Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o')
$etw=& "$env:SystemRoot/System32/logman.exe" query -ets
if($LASTEXITCODE){throw 'ETW status unavailable'}
@{boot=$t;search=$s.Status.ToString();startup=$s.StartType.ToString();wpr=[bool]($etw -match 'WPR_initiated')} | ConvertTo-Json -Compress"""
    return json.loads(subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-Command',cmd]))

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def validate(src,settings):
    for name,expected in settings['files'].items():
        if digest(src/name)!=expected:raise ValueError('Datei geaendert: '+name)
    v=struct.unpack_from('<11I',(src/'10.bcp').read_bytes())
    if v[2:8]!=(10,2560,1440,10733852,128*1024**2,0):raise ValueError('Profil passt nicht')

def run(src,root,env):
    settings=json.loads((root/'baseline.json').read_text())
    boot=dt.datetime.fromisoformat(env['boot'])
    if boot<=dt.datetime.fromisoformat(settings['boot']):
        raise ValueError('Noch kein neuer Neustart seit Vorbereitung.')
    stamp=dt.datetime.fromisoformat((src/'GDI-Launcher.log').read_text().split()[0])
    if stamp<boot:raise ValueError('Kein aktueller Launcher-Start')
    if env['search']!='Stopped' or env['startup']!='Disabled' or env['wpr']:
        raise ValueError('WSearch oder WPR aktiv. Referenz nicht vergleichbar.')
    prior=sorted(root.glob('Login-*/boot.json'))
    entry=next((x.parent for x in prior if json.loads(x.read_text())['boot']==env['boot']),None)
    if entry:
        if not all((entry/name).read_bytes()==(src/name).read_bytes() for name in ('GDI-Live.bin','GDI-Launcher.log','GDI-Frames.log')):
            raise ValueError('Dieser Neustart wurde bereits gesichert. Anderer Lauf erkannt.')
        print('Dieser Neustart wurde bereits gesichert.')
    else:
        if len(prior)>=3:raise ValueError('Drei Referenzmessungen bereits vorhanden')
        # Retain raw files on failed validation without counting them as a reference.
        tmp=Path(tempfile.mkdtemp(prefix='pending-',dir=root))
        capture(src,Path(tmp),'Login')
        folder=next(Path(tmp).glob('Login-*'))
        h=json.loads((folder/'summary.json').read_text())
        if (h['initialFrames'],h['startBytes'])!=(14,10733852):raise ValueError('Startpuffer')
        (folder/'boot.json').write_text(json.dumps(env,indent=2))
        validate(src,settings)
        entry=root/folder.name
        folder.rename(entry)
        tmp.rmdir()
    count=len(list(root.glob('Login-*/verified')))
    dest=root/('Simulation-'+str(count))
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            stage=Path(tmp)/'model'
            optimize(src/'10.gt',stage,reference=root)
            stage.rename(dest)
    cases=json.loads((dest/'delays.json').read_text())
    for i,runpath in enumerate(sorted(root.glob('Login-*/verified')),1):
        with (runpath.parent/'GDI-Live.io.csv').open() as f:
            if cases['D1-10-'+str(i)]!=[int(r['endUs'])-int(r['beginUs']) for r in csv.DictReader(f)]:
                raise ValueError('Profilimport unvollstaendig')
    print('OK - Referenz gesichert und importiert',count,'/ 3')

if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),environment())
