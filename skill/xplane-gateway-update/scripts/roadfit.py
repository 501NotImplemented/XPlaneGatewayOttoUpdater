"""Compare traced road axes with the imagery and report every stretch that lies beside the real road.

  python roadfit.py MOSAIC.png roads.json --mpp 0.408 [--pad 0] [--max-off 2.0]

roads.json: [{"name": "south road", "half": 6, "axis": [[x, y], ...], "dark": false}, ...] in mosaic pixels (x may be negative with --pad).
For each road a brightness profile is taken across the axis every ~3 m; the bright band of the road's width with the best
contrast to its own verges is the real road. "dark": true is for a road darker than its verges. Prints stretches whose median offset is larger than --max-off metres:
start and end point, offset (+ = to the right of the axis direction) and the point the axis should go through.
snap() moves an axis onto that band (import it from a layout generator). Roads under trees or without contrast are listed as "unsure": check those by eye. Exit code 1 if anything is off.
"""
import argparse, json, math, sys
import numpy as np
from PIL import Image, ImageFilter
Image.MAX_IMAGE_PIXELS = None


def samples(axis, step):
    for a, b in zip(axis, axis[1:]):
        n = max(1, round(math.dist(a, b)/step)); d = ((b[0]-a[0])/math.dist(a, b), (b[1]-a[1])/math.dist(a, b))
        for i in range(n): yield (a[0]+(b[0]-a[0])*i/n, a[1]+(b[1]-a[1])*i/n), d


def fit(v, axis, half, mpp, reach=12., step=3., pad=0):
    """[(point, normal, offset px, contrast)] along the axis"""
    R = int(reach/mpp); half = max(2, int(round(half))); m = max(3, int(round(2/mpp))); H, W = v.shape; out = []
    for p, d in samples(axis, step/mpp):
        n = (-d[1], d[0]); o = np.arange(-R-half-m, R+half+m+1); rows = []
        for s in np.linspace(-step/mpp, step/mpp, 7):
            x = np.clip((p[0]+pad+d[0]*s+n[0]*o).round().astype(int), 0, W-1); y = np.clip((p[1]+d[1]*s+n[1]*o).round().astype(int), 0, H-1); rows.append(v[y, x])
        q = np.median(rows, 0); c = np.concatenate([[0], np.cumsum(q)]); best = (0, -1e9); here = 0
        for k in range(-R, R+1):
            i = k+R+half+m; mean = lambda a, b: (c[b]-c[a])/(b-a)
            z = mean(i-half, i+half+1)-max(mean(i-half-m, i-half), mean(i+half+1, i+half+m+1))
            if k == 0: here = z
            if z > best[1]: best = (k, z)
        out.append((p, n, best[0], best[1], here))
    return out


def check(v, axis, half, mpp, max_off=2.0, min_contrast=8., pad=0, reach=6.):
    f = fit(v, axis, half, mpp, reach=reach, pad=pad); bad, unsure = [], 0; run = []
    for i in range(len(f)):
        w = [g for g in f[max(0, i-2):i+3] if g[3] >= min_contrast]
        if len(w) < 3: unsure += 1; ok = True
        else:
            o = float(np.median([g[2] for g in w])); spread = float(np.median([abs(g[2]-o) for g in w]))
            ok = abs(o)*mpp <= max_off or spread*mpp > 1
            if spread*mpp > 1: unsure += 1
        if not ok: run.append((f[i], o))
        if (ok or i == len(f)-1) and run:
            if len(run) >= 3: bad.append(run)
            run = []
    return bad, unsure/max(1, len(f))


def snap(v, axis, half, mpp, reach=5., step=3., pad=0, soft=80.):
    """axis moved onto the bright band: the smoothest path (dynamic programming) through the contrast along the road"""
    R = int(reach/mpp); half = max(2, int(round(half))); m = max(3, int(round(2/mpp))); H, W = v.shape; P = list(samples(axis, step/mpp)); a, b = axis[-2], axis[-1]
    P.append((b, ((b[0]-a[0])/math.dist(a, b), (b[1]-a[1])/math.dist(a, b)))); o = np.arange(-R-half-m, R+half+m+1); ks = np.arange(-R, R+1); S = []
    for p, d in P:
        rows = []
        for s in np.linspace(-step/mpp, step/mpp, 7):
            x = np.clip((p[0]+pad+d[0]*s-d[1]*o).round().astype(int), 0, W-1); y = np.clip((p[1]+d[1]*s+d[0]*o).round().astype(int), 0, H-1); rows.append(v[y, x])
        c = np.concatenate([[0], np.cumsum(np.median(rows, 0))]); i = ks+R+half+m; mean = lambda u, w: (c[w]-c[u])/(w-u)
        z = np.clip(mean(i-half, i+half+1)-(mean(i-half-m, i-half)+mean(i+half+1, i+half+m+1))/2, 0, None)
        S.append(z/(1+z/soft)-.25*abs(ks))      # compressed, so a bright slab nearby does not outweigh the road
    J = 2; best = S[0].copy(); back = []
    for z in S[1:]:
        e = np.full((2*J+1, len(ks)), -1e9)
        for j in range(-J, J+1):
            src = np.arange(len(ks))-j; ok = (src >= 0) & (src < len(ks)); e[j+J, ok] = best[src[ok]]-2.*j*j
        q = e.argmax(0); back.append(q-J); best = e.max(0)+z
    k = int(best.argmax()); off = [k]
    for q in back[::-1]: k -= int(q[k]); off.append(k)
    off = (np.array(off[::-1])-R).astype(float); pp = np.pad(off, 2, mode='edge'); off = np.convolve(pp, np.ones(5)/5, 'valid')
    return [(p[0]-d[1]*k, p[1]+d[0]*k) for (p, d), k in zip(P, off)]


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('mosaic'); a.add_argument('roads'); a.add_argument('--mpp', type=float, required=True); a.add_argument('--pad', type=int, default=0); a.add_argument('--max-off', type=float, default=2.0)
    a = a.parse_args(); v = np.asarray(Image.open(a.mosaic).convert('RGB').filter(ImageFilter.GaussianBlur(.8))).astype(np.float32).max(2); n = 0
    for r in json.load(open(a.roads, encoding='utf-8')):
        bad, un = check(255-v if r.get('dark') else v, r['axis'], r['half'], a.mpp, a.max_off, pad=a.pad)
        for run in bad:
            n += 1; (g, o) = run[len(run)//2]; p, nn = g[0], g[1]; worst = max(abs(x[1]) for x in run)*a.mpp
            print(f"OFF {r['name']}: {tuple(round(c) for c in run[0][0][0])}..{tuple(round(c) for c in run[-1][0][0])} by {o*a.mpp:+.1f} m (max {worst:.1f}); axis should pass ({p[0]+nn[0]*o:.0f}, {p[1]+nn[1]*o:.0f})")
        if un > .5: print(f"unsure {r['name']}: {un:.0%} without a clear bright band - check by eye")
    print(f"{n} stretch(es) off by more than {a.max_off} m"); return 1 if n else 0


if __name__ == '__main__': sys.exit(main())
