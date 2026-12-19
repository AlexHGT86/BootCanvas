# Run manually after each reboot. Do not start the player from this script.
import datetime as dt,json,sys
from pathlib import Path
from Reference10 import environment,digest
from diagnostics.Capture53 import capture
from ReplayRate import windows
from Optimize import table

def archive(src,root,env):
    settings=json.loads((root/'manifest.json').read_text())
    stamp=dt.datetime.fromisoformat((src/'GDI-Launcher.log').read_text().split()[0])
    boot=dt.datetime.fromisoformat(env['boot'])
    if stamp<boot or boot<=dt.datetime.fromisoformat(settings['prepared']):
        raise ValueError('Kein neuer Anmeldelauf')
    if env['search']!='Stopped' or env['startup']!='Disabled' or env['wpr']:
        raise ValueError('Abweichende Messbedingungen')
    previous=list(root.glob('Login-*/boot.json'))
    if any(json.loads(p.read_text())['boot']==env['boot'] for p in previous):
        print('Neustart bereits archiviert')
        return
    if len(previous)>=3:raise ValueError('Messreihe abgeschlossen')
    for name,value in settings['files'].items():
        if digest(src/name)!=value:raise ValueError('Build mismatch '+name)
    capture(src,root,'Login')
    dest=root/('Login-'+stamp.strftime('%Y%m%d-%H%M%S-%f'))
    h=json.loads((dest/'summary.json').read_text())
    if (h['targetFPS'],h['frames'],h['initialFrames'])!=(30,120,85):raise ValueError('Profil')
    table(dest/'windows.csv',windows(dest))
    (dest/'boot.json').write_text(json.dumps(env,indent=2))
    print('Vollstaendig gesichert',len(previous)+1,'/ 3')
if __name__=='__main__':archive(Path(sys.argv[1]),Path(sys.argv[2]),environment())
