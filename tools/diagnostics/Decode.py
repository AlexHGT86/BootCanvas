from pathlib import Path
import struct,csv,sys
def decode(path):
    path=Path(path)
    buf=path.read_bytes()
    assert len(buf)==4096
    header=dict(zip('pid ready openStart openEnd headerStart headerEnd finalWait waitDone returned result destroyStart destroyEnd summary exiting exitCode overhead'.split(),struct.unpack_from('<16I',buf)))
    names='number due ioStart ioEnd bytes crcStart crcEnd waitStart waitEnd drawStart drawEnd actual cumulative completed decodeStart decodeEnd'.split()
    rows=[]
    for i in range(60):
        r=dict(zip(names,struct.unpack_from('<16I',buf,64+64*i)))
        if not any(r.values()):break
        assert r['number']==i
        for key in ('io','crc','wait','draw','decode'):
            a,b=r[key+'Start'],r[key+'End']
            r[key+'Duration']=b-a if a and b else ''
        r['late']=max(0,r['drawStart']-r['due']) if i and r['drawStart'] and r['due'] else ''
        r['nominal']=100000*i
        r['interval']=r['actual']-rows[-1]['actual'] if i and r['actual'] else ''
        rows.append(r)
    if not header['returned']:header['result']=''
    if not header['exiting']:header['exitCode']=''
    for suffix,data in [('events',[header]),('frames',rows)]:
        if data:
            with path.with_suffix('.'+suffix+'.csv').open('w',newline='') as f:
                out=csv.DictWriter(f,fieldnames=data[0]);out.writeheader();out.writerows(data)
    return header,rows
if __name__=='__main__':
    for file in sys.argv[1:] or ['GDI-Live.bin']:
        print(file,decode(file)[0])
