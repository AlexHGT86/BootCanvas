"""Original expanding cyan pulse on a dark field. Frame zero is implicit."""
def frames():
    for i in range(1, 40):
        r = min(i, 40-i)
        x, y = 44*r, 24*r
        edge = bytes((253, 210, 62))
        bg = bytes((19, 12, 6))
        blank = bg * 2560
        cap = bg*(1280-x) + edge*(2*x) + bg*(1280-x)
        mid = bg*(1280-x) + edge*10 + bg*(2*x-20) + edge*10 + bg*(1280-x)
        half = blank*(720-y) + cap*10
        yield half + mid*(2*y-20) + cap*10 + blank*(720-y)

if __name__ == '__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools/converter'))
    from Pack import pack
    pack(frames(), Path(sys.argv[1]))
