"""Compare two capture folders: pixel change per screen and structure changes."""
import json, sys, os
from PIL import Image, ImageChops

a, b = sys.argv[1], sys.argv[2]
sa = json.load(open(os.path.join(a, 'structure.json')))
sb = json.load(open(os.path.join(b, 'structure.json')))
rows = []
for k in sorted(set(sa) | set(sb)):
    pa, pb = os.path.join(a, k + '.png'), os.path.join(b, k + '.png')
    pct = None
    if os.path.exists(pa) and os.path.exists(pb):
        d = ImageChops.difference(Image.open(pa).convert('RGB'), Image.open(pb).convert('RGB')).convert('L')
        pct = 100.0 * sum(1 for p in d.getdata() if p > 16) / (d.width * d.height)
    ch = [f for f in ('columns', 'labels', 'tabs', 'buttons') if (sa.get(k) or {}).get(f) != (sb.get(k) or {}).get(f)]
    rows.append((pct if pct is not None else -1, k, ch))
for pct, k, ch in sorted(rows, reverse=True):
    print(f"{k:28s} {'n/a' if pct < 0 else f'{pct:5.1f}%'}  structure changed: {', '.join(ch) or '-'}")
